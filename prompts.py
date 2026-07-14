"""
SPARQL Query Generation Prompt Templates
=========================================
This module provides three prompt engineering strategies for GPT-4:
1. Zero-Shot: Minimal guidance
2. Few-Shot: Learning from examples
3. Chain-of-Thought: Explicit reasoning steps
"""

import rdflib
from rdflib import Graph, Namespace
from collections import defaultdict
# System prompt for all GPT-4 interactions
SYSTEM_PROMPT = """You are an expert in knowledge graphs and SPARQL query generation. Your task is to generate SPARQL queries based on provided competency questions and a given schema.

Guidelines:
- Use the schema provided in the context block to determine appropriate classes, properties, and relationships.
- Ensure queries follow SPARQL syntax and use prefixes correctly.
- Generate queries that efficiently retrieve relevant data while optimizing performance.
- If multiple valid queries exist, choose the most concise and efficient one.
- Preserve the intent of the competency question while ensuring syntactic correctness.
- Give only the SPARQL query and nothing else.
- Don't use external ones unless specified."""

def load_schema(schema_path='schema_info.txt'):
    """
    Load the formatted schema from file.
    
    Args:
        schema_path: Path to the schema file
    
    Returns:
        str: Schema content
    """
    with open(schema_path, 'r', encoding='utf-8') as f:
        return f.read()


def get_zero_shot_prompt(question, schema_path='schema_info.txt'):
    """
    Generate a zero-shot prompt for SPARQL query generation.
    
    Args:
        question: Natural language question
        schema_path: Path to the schema file
    
    Returns:
        str: Complete prompt with schema and question
    """
    schema = load_schema(schema_path)
    
    prompt = f"""You are a SPARQL query generator for RDF knowledge graphs. Your task is to convert natural language questions into valid SPARQL queries.

{schema}

TASK:
Generate a valid SPARQL query for the following question.

OUTPUT REQUIREMENTS:
- Return ONLY the SPARQL query
- Do NOT include markdown formatting (no ```sparql blocks)
- Do NOT include explanations or comments
- Include the PREFIX declaration at the start
- Use the namespace prefix : for all entities and properties

QUESTION:
{question}

SPARQL QUERY:"""
    
    return prompt


def get_few_shot_prompt(question, schema_path='schema_info.txt'):
    """
    Generate a few-shot prompt with example question-query pairs.
    
    Args:
        question: Natural language question
        schema_path: Path to the schema file
    
    Returns:
        str: Complete prompt with schema, examples, and question
    """
    schema = load_schema(schema_path)
    
    prompt = f"""You are a SPARQL query generator for RDF knowledge graphs. Your task is to convert natural language questions into valid SPARQL queries.

{schema}

EXAMPLES:

Example 1 - Simple Lookup:
Question: What is the title of Publication30?
SPARQL Query:
PREFIX : <http://example.org/coreScholar#>
SELECT ?title WHERE {{
  :Publication30 :hasTitle ?title .
}}

Example 2 - Filter Query:
Question: List publications that were published in 2016.
SPARQL Query:
PREFIX : <http://example.org/coreScholar#>
SELECT ?pub WHERE {{
  ?pub :dateOfPublication ?date .
  FILTER(CONTAINS(STR(?date), "2016"))
}}

Example 3 - Aggregation Query:
Question: How many publications are there in total?
SPARQL Query:
PREFIX : <http://example.org/coreScholar#>
SELECT (COUNT(?pub) AS ?count) WHERE {{
  ?pub a :Publication .
}}

Example 4 - Multi-hop Query:
Question: List all publications that were submitted by elisabeth_shook.
SPARQL Query:
PREFIX : <http://example.org/coreScholar#>
SELECT ?pub WHERE {{
  ?pub :submittedBy :elisabeth_shook .
}}

OUTPUT REQUIREMENTS:
- Return ONLY the SPARQL query
- Do NOT include markdown formatting (no ```sparql blocks)
- Do NOT include explanations or comments
- Include the PREFIX declaration at the start
- Use the namespace prefix : for all entities and properties

QUESTION:
{question}

SPARQL QUERY:"""
    
    return prompt


def get_chain_of_thought_prompt(question, schema_path='schema_info.txt'):
    """
    Generate a chain-of-thought prompt that encourages step-by-step reasoning.
    
    Args:
        question: Natural language question
        schema_path: Path to the schema file
    
    Returns:
        str: Complete prompt with schema, reasoning instructions, and question
    """
    schema = load_schema(schema_path)
    
    prompt = f"""You are a SPARQL query generator for RDF knowledge graphs. Your task is to convert natural language questions into valid SPARQL queries using step-by-step reasoning.

{schema}

REASONING PROCESS:
Before generating the SPARQL query, analyze the question using these steps:

Step 1 - Entity Identification:
- What specific entities are mentioned in the question?
- What are their types? (Publication, Agent, Author, etc.)
- What are their URIs? (e.g., :Publication30, :Agent246)

Step 2 - Property Selection:
- What properties are needed to answer the question?
- Check the schema for exact property names
- Note the domain and range of each property

Step 3 - Relationship Analysis:
- Is this a direct property lookup (single-hop)?
- Does it require traversing relationships (multi-hop)?
- What is the relationship path? (e.g., Publication → Author → Agent)

Step 4 - Query Type Determination:
- Simple SELECT query?
- Filtering required (FILTER clause)?
- Aggregation needed (COUNT, SUM, AVG)?
- Grouping required (GROUP BY)?
- Ordering needed (ORDER BY)?

Step 5 - SPARQL Construction:
- What variables are needed?
- What triple patterns match the requirements?
- What additional clauses are needed (FILTER, ORDER BY, LIMIT)?

OUTPUT FORMAT:
First, provide your reasoning following the 5 steps above.
Then, provide the SPARQL query.

REASONING:
[Your step-by-step analysis here]

SPARQL QUERY:
[The complete query with PREFIX declaration]

REQUIREMENTS:
- Do NOT include markdown formatting (no ```sparql blocks)
- Include the PREFIX declaration at the start
- Use the namespace prefix : for all entities and properties

QUESTION:
{question}

YOUR RESPONSE:"""
    
    return prompt


def get_all_prompts(question, schema_path='schema_info.txt'):
    """
    Generate all three prompt types for a given question.
    
    Args:
        question: Natural language question
        schema_path: Path to the schema file
    
    Returns:
        dict: Dictionary with keys 'zero_shot', 'few_shot', 'chain_of_thought'
    """
    return {
        'zero_shot': get_zero_shot_prompt(question, schema_path),
        'few_shot': get_few_shot_prompt(question, schema_path),
        'chain_of_thought': get_chain_of_thought_prompt(question, schema_path)
    }
    