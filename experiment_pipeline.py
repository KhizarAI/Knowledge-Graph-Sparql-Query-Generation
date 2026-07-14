"""
Experiment Pipeline for SPARQL Query Generation Evaluation
Runs GPT-4 experiments with three prompt strategies and evaluates results.
"""

import csv
import json
import re
import time
import requests
from openai import OpenAI
from prompts import get_zero_shot_prompt, get_few_shot_prompt, get_chain_of_thought_prompt, SYSTEM_PROMPT


# Configuration
OPENAI_API_KEY = "your-api-key-here"
FUSEKI_ENDPOINT = "http://localhost:3030/corescholar/query"
QUESTIONS_FILE = "questions.csv"
RESULTS_FILE = "experiment_results.csv"
GPT_MODEL = "gpt-4-0613"


def load_questions(filepath=QUESTIONS_FILE):
    """Load questions from CSV file."""
    questions = []
    with open(filepath, 'r', encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for row in reader:
            questions.append({
                'id': row['id'],
                'complexity': row['complexity'],
                'question_type': row['question_type'],
                'question': row['question'],
                'gold_sparql': row['sparql']
            })
    print(f"✓ Loaded {len(questions)} questions from {filepath}")
    return questions


def call_gpt4(prompt, api_key, model=GPT_MODEL, temperature=0, system_prompt=None):
    """
    Call OpenAI GPT-4 API with the given prompt
    
    Args:
        prompt: The complete prompt string
        api_key: OpenAI API key
        model: Model name (default: gpt-4)
        temperature: Sampling temperature (0 = deterministic)
        system_prompt: System prompt to guide GPT-4 behavior (optional)
    
    Returns:
        str: GPT-4 response text
    """
    try:
        client = OpenAI(api_key=api_key)
        
        # Build messages array with system prompt if provided
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        
        response = client.chat.completions.create(
            model=model,
            messages=messages,
            temperature=temperature
        )
        return response.choices[0].message.content.strip()
    except Exception as e:
        raise Exception(f"GPT-4 API Error: {str(e)}")


def extract_sparql(gpt_response):
    """
    Extract SPARQL query from GPT-4 response.
    Handles markdown code blocks and plain text.
    
    Tries multiple extraction patterns in order:
    1. Markdown sparql code block: ```sparql...```
    2. Markdown sql code block: ```sql...``` (GPT sometimes uses wrong tag)
    3. Plain text starting with PREFIX
    4. Anywhere in text: PREFIX...SELECT/ASK/CONSTRUCT/DESCRIBE pattern
    5. Anywhere with SELECT/ASK/CONSTRUCT/DESCRIBE keywords
    
    Args:
        gpt_response: Raw GPT-4 response text
    
    Returns:
        str: Extracted SPARQL query
    
    Raises:
        ValueError: If no SPARQL query found in response
    """
    # Pattern 1: Try to extract from ```sparql code block or ``` block
    # Regex: ```(?:sparql)? = optional "sparql" after backticks
    #        \s*\n = optional whitespace and newline
    #        (.*?) = capture query content (non-greedy)
    #        \n``` = closing backticks
    sparql_block = re.search(r'```(?:sparql)?\s*\n(.*?)\n```', gpt_response, re.DOTALL | re.IGNORECASE)
    if sparql_block:
        return sparql_block.group(1).strip()
    
    # Pattern 2: Try to extract from ```sql code block
    # GPT-4 sometimes mistakenly tags SPARQL as SQL
    sql_block = re.search(r'```sql\s*\n(.*?)\n```', gpt_response, re.DOTALL | re.IGNORECASE)
    if sql_block:
        return sql_block.group(1).strip()
    
    # Pattern 3: Check if response starts with PREFIX (likely clean SPARQL without markdown)
    if gpt_response.strip().startswith('PREFIX'):
        return gpt_response.strip()
    
    # Pattern 4: Try to find PREFIX ... SELECT/ASK/CONSTRUCT/DESCRIBE pattern anywhere
    # Regex: PREFIX.*? = PREFIX followed by anything (non-greedy)
    #        (?:SELECT|ASK|CONSTRUCT|DESCRIBE) = any of these keywords
    #        .* = followed by anything to end
    sparql_pattern = re.search(r'(PREFIX.*?(?:SELECT|ASK|CONSTRUCT|DESCRIBE).*)', 
                               gpt_response, re.DOTALL | re.IGNORECASE)
    if sparql_pattern:
        return sparql_pattern.group(1).strip()
    
    # Pattern 5: Last resort - if response contains SPARQL keywords, return whole response
    # Regex: \b = word boundary, ensures whole word match
    if re.search(r'\b(SELECT|ASK|CONSTRUCT|DESCRIBE)\b', gpt_response, re.IGNORECASE):
        return gpt_response.strip()
    
    # No valid SPARQL found - raise error
    raise ValueError("Could not extract SPARQL query from response")


def execute_sparql_on_fuseki(sparql_query, endpoint=FUSEKI_ENDPOINT):
    """
    Execute SPARQL query on Fuseki endpoint.
    
    Args:
        sparql_query: SPARQL query string
        endpoint: Fuseki SPARQL endpoint URL
    
    Returns:
        dict: Query results or error information
    """
    try:
        # Send POST request to Fuseki with query
        response = requests.post(
            endpoint,
            data={'query': sparql_query},  # Form-encoded query parameter
            headers={'Accept': 'application/sparql-results+json'},  # Request JSON format
            timeout=30  # 30 second timeout
        )
        
        # Check HTTP status code
        if response.status_code == 200:
            # Success - return parsed JSON results
            return {
                'status': 'success',
                'results': response.json()
            }
        else:
            # HTTP error - return status code and message
            return {
                'status': 'error',
                'message': f"HTTP {response.status_code}: {response.text[:200]}"  # Truncate long errors
            }
    except Exception as e:
        # Network or parsing error
        return {
            'status': 'error',
            'message': str(e)
        }


def clean_fuseki_result(fuseki_result_json):
    """
    Extract clean values from Fuseki JSON result for easier comparison.
    
    Simplifies the nested Fuseki JSON structure to just the result values,
    removing type/datatype metadata. Handles errors and empty results.
    
    Args:
        fuseki_result_json: JSON string or dict from Fuseki execution
    
    Returns:
        str: Simplified result string:
            - "ERROR: message" for error responses
            - "NO RESULTS" for empty result sets
            - "value" for single result
            - "[N results] val1; val2; ..." for multiple results (first 5)
            - "PARSE ERROR: message" if JSON parsing fails
    """
    try:
        # Parse JSON string if needed
        if isinstance(fuseki_result_json, str):
            result = json.loads(fuseki_result_json)
        else:
            result = fuseki_result_json
        
        # Check for error status in our wrapper dict
        if result.get('status') == 'error':
            return f"ERROR: {result.get('message', 'Unknown error')}"
        
        # Navigate Fuseki's nested JSON structure: results -> results -> bindings
        # This is Fuseki's standard response format for SELECT queries
        bindings = result.get('results', {}).get('results', {}).get('bindings', [])
        
        # Handle empty results
        if not bindings:
            return "NO RESULTS"
        
        # Extract just the values from each binding
        # Each binding is a dict of {variable: {type, value, datatype}}
        # We only want the 'value' part
        clean_values = []
        for binding in bindings:
            row_values = []
            for var, value_dict in binding.items():
                val = value_dict.get('value', '')
                row_values.append(val)
            # Join multiple variables in one row with ' | '
            clean_values.append(' | '.join(row_values))
        
        # Format output based on number of results
        if len(clean_values) == 1:
            # Single result - return value directly
            return clean_values[0]
        else:
            # Multiple results - show count and first 5 for readability
            return f"[{len(clean_values)} results] " + '; '.join(clean_values[:5])
    
    except Exception as e:
        # JSON parsing or structure navigation failed
        return f"PARSE ERROR: {str(e)}"


def run_single_experiment(question, strategy, api_key):
    """
    Run a single experiment: generate prompt, call GPT-4, execute SPARQL.
    
    Args:
        question: Question dict from questions.csv
        strategy: 'zero_shot', 'few_shot', or 'chain_of_thought'
        api_key: OpenAI API key
    
    Returns:
        dict: Experiment result
    """
    result = {
        'question_id': question['id'],
        'strategy': strategy,
        'question_text': question['question'],
        'gold_sparql': question['gold_sparql'],
        'gpt4_response': None,
        'generated_sparql': None,
        'fuseki_result': None,
        'error_message': None
    }
    
    try:
        # Generate prompt based on selected strategy
        if strategy == 'zero_shot':
            prompt = get_zero_shot_prompt(question['question'])
        elif strategy == 'few_shot':
            prompt = get_few_shot_prompt(question['question'])
        elif strategy == 'chain_of_thought':
            prompt = get_chain_of_thought_prompt(question['question'])
        else:
            raise ValueError(f"Unknown strategy: {strategy}")
        
        # Call GPT-4 API with the prompt and system prompt
        gpt_response = call_gpt4(prompt, api_key, system_prompt=SYSTEM_PROMPT)
        result['gpt4_response'] = gpt_response
        
        # Extract SPARQL query from GPT-4's response
        try:
            sparql = extract_sparql(gpt_response)
            result['generated_sparql'] = sparql
        except ValueError as e:
            # SPARQL extraction failed - record error and return
            result['error_message'] = f"SPARQL Extraction Failed: {str(e)}"
            return result
        
        # Execute the generated SPARQL query on Fuseki
        fuseki_result = execute_sparql_on_fuseki(sparql)
        result['fuseki_result'] = json.dumps(fuseki_result)
        
        # Check if Fuseki execution had errors
        if fuseki_result['status'] == 'error':
            result['error_message'] = f"Fuseki Error: {fuseki_result['message']}"
        
    except Exception as e:
        # Unexpected error during experiment
        result['error_message'] = str(e)
    
    return result


def save_results_header(filepath=RESULTS_FILE):
    """Create results CSV file with headers."""
    with open(filepath, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            'experiment_id',
            'question_id',
            'strategy',
            'question_text',
            'gold_sparql',
            'gpt4_response',
            'generated_sparql',
            'fuseki_result',
            'error_message'
        ])
    print(f"✓ Created results file: {filepath}")


def append_result(result, experiment_id, filepath=RESULTS_FILE):
    """Append a single result to the CSV file."""
    with open(filepath, 'a', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        writer.writerow([
            experiment_id,
            result['question_id'],
            result['strategy'],
            result['question_text'],
            result['gold_sparql'],
            result['gpt4_response'],
            result['generated_sparql'],
            result['fuseki_result'],
            result['error_message']
        ])


def run_all_experiments(api_key=OPENAI_API_KEY):
    """
    Run all experiments: 22 questions × 3 strategies = 66 experiments.
    
    Args:
        api_key: OpenAI API key
    """
    if api_key == "your-api-key-here":
        print("ERROR: Please set your OpenAI API key in the OPENAI_API_KEY variable")
        return
    
    print("="*70)
    print("SPARQL QUERY GENERATION EXPERIMENT PIPELINE")
    print("="*70)
    print()
    
    # Load questions
    questions = load_questions()
    strategies = ['zero_shot', 'few_shot', 'chain_of_thought']
    total_experiments = len(questions) * len(strategies)
    
    print(f"Questions: {len(questions)}")
    print(f"Strategies: {len(strategies)}")
    print(f"Total experiments: {total_experiments}")
    print()
    
    # Create results list - collect all results in memory before writing
    # This avoids file locking issues and ensures atomic writes
    all_results = []
    
    # Run experiments
    experiment_id = 1
    successful = 0
    failed = 0
    
    print("Starting experiments...")
    print()
    
    # Iterate through all questions
    for i, question in enumerate(questions, 1):
        print(f"Question {i}/{len(questions)} (ID: {question['id']}): {question['question'][:60]}...")
        
        # Try each prompt strategy for this question
        for strategy in strategies:
            print(f"  → Running {strategy}...", end=' ')
            
            try:
                # Run single experiment
                result = run_single_experiment(question, strategy, api_key)
                all_results.append(result)  # Collect in memory
                
                # Check if experiment succeeded or failed
                if result['error_message']:
                    print(f"⚠ FAILED: {result['error_message'][:50]}")
                    failed += 1
                else:
                    print("✓ SUCCESS")
                    successful += 1
                
                experiment_id += 1
                
                # Rate limiting: wait 2 seconds between API calls to avoid hitting OpenAI limits
                # OpenAI has rate limits (e.g., 3 requests/min for free tier)
                time.sleep(2)
                
            except Exception as e:
                # Unexpected error - log and continue
                print(f"ERROR: {str(e)[:50]}")
                
                # Save error result so we don't lose data
                error_result = {
                    'question_id': question['id'],
                    'strategy': strategy,
                    'question_text': question['question'],
                    'gold_sparql': question['gold_sparql'],
                    'gpt4_response': None,
                    'generated_sparql': None,
                    'fuseki_result': None,
                    'error_message': str(e)
                }
                all_results.append(error_result)
                failed += 1
                experiment_id += 1
        
        print()  # Blank line between questions
    
    # Write all results to CSV file at once (batch write)
    # Avoids file locking issues that can occur with repeated opens/closes
    print("Saving all results to file...")
    with open(RESULTS_FILE, 'w', newline='', encoding='utf-8') as f:
        writer = csv.writer(f)
        
        # Write CSV header row
        writer.writerow([
            'experiment_id',
            'question_id',
            'strategy',
            'question_text',
            'gold_sparql',
            'gpt4_response',
            'generated_sparql',
            'fuseki_result',
            'cleaned_fuseki_result',  # Simplified result for easier evaluation
            'error_message'
        ])
        
        # Write all experiment results
        for i, result in enumerate(all_results, 1):
            # Clean the Fuseki result for easier human reading
            cleaned_result = clean_fuseki_result(result['fuseki_result']) if result['fuseki_result'] else None
            
            writer.writerow([
                i,
                result['question_id'],
                result['strategy'],
                result['question_text'],
                result['gold_sparql'],
                result['gpt4_response'],
                result['generated_sparql'],
                result['fuseki_result'],  # Raw JSON
                cleaned_result,  # Cleaned values
                result['error_message']
            ])
    print(f"✓ Saved {len(all_results)} experiments to {RESULTS_FILE}")
    
    # Print summary statistics
    print("="*70)
    print("EXPERIMENTS COMPLETED")
    print("="*70)
    print(f"Total experiments: {total_experiments}")
    print(f"Successful: {successful}")
    print(f"Failed: {failed}")
    print(f"Success rate: {successful/total_experiments*100:.1f}%")
    print()
    print(f"Results saved to: {RESULTS_FILE}")
    print("="*70)


if __name__ == "__main__":
    # Check if API key is set
    if OPENAI_API_KEY == "your-api-key-here":
        print()
        print("="*70)
        print("SETUP REQUIRED")
        print("="*70)
        print("Please set your OpenAI API key:")
        print("1. Open experiment_pipeline.py")
        print("2. Replace 'your-api-key-here' with your actual API key")
        print("3. Run this script again")
        print("="*70)
    else:
        run_all_experiments(OPENAI_API_KEY)
