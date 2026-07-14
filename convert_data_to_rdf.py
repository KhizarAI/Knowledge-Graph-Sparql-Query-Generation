"""Convert sampled publication data from TSV files to RDF Turtle format.

This script intelligently samples publications from the CoreScholar dataset
and converts them to RDF triples. The sampling is designed to:
1. Select publications with the most complete data
2. Ensure diversity across Fields of Study
3. Include related authors and agents

Output: instances.ttl file with RDF triples for Fuseki loading
"""

import os
import random
from collections import defaultdict
from datetime import datetime

# Configuration
DATA_DIR = "data/data"  # Directory containing TSV data files
OUTPUT_FILE = "instances.ttl"  # Output RDF file
SAMPLE_SIZE = 150  # Number of publications to sample

# Data dictionary to store all loaded entities and relationships
data = {
    'publication_entities': [],  # List of all publication IDs
    'author_entities': [],  # List of all author role IDs  
    'role_entities': [],  # List of all role IDs
    'titles': {},  # pub_id -> title string
    'abstracts': {},  # pub_id -> abstract text
    'dois': {},  # pub_id -> DOI string
    'authors': {},  # pub_id -> [author_role_ids] (list of contributors)
    'submitted_by': {},  # pub_id -> submitting_author_id
    'fos': {},  # pub_id -> [field_of_study strings] (can have multiple)
    'pub_types': {},  # pub_id -> publication_type
    'dates': {},  # pub_id -> date string
    'volumes': {},  # pub_id -> volume_number
    'issues': {},  # pub_id -> issue_number
    'articles': {},  # pub_id -> article_number
    'agent_roles': defaultdict(dict),  # agent_id -> {role_id, firstName, familyName, email}
    'pub_states': {}  # pub_id -> publication_state
}

def load_data():
    """Load all publication data from TSV files into memory.
    
    Reads 12+ TSV files containing different aspects of publication data:
    - Entities: Publications, Authors, Roles
    - Properties: Titles, Abstracts, DOIs, Field of Study, Dates, etc.
    - Relationships: Author contributions, submissions, agent roles
    
    All data is stored in the global 'data' dictionary for fast lookup.
    """
    # Load all publication entity IDs (one ID per line)
    with open(f"{DATA_DIR}/Publication_Entities.txt", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 1:
                data['publication_entities'].append(parts[0])
    
    # Load all author role entity IDs
    with open(f"{DATA_DIR}/Author_Entities.txt", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 1:
                data['author_entities'].append(parts[0])
    
    # Load all role entity IDs  
    with open(f"{DATA_DIR}/Role_Entities.txt", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 1:
                data['role_entities'].append(parts[0])
    
    # Load publication titles (TSV format: subject, predicate, object)
    # Column 0 = pub_id, Column 2 = title text
    with open(f"{DATA_DIR}/Publication_Relationship_Title.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                data['titles'][parts[0]] = parts[2]
    
    # Load publication abstracts (TSV: pub_id, predicate, abstract_text)
    with open(f"{DATA_DIR}/Publication_Relationship_Abstract.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                data['abstracts'][parts[0]] = parts[2]
    
    # Load Digital Object Identifiers (TSV: pub_id, predicate, DOI)
    with open(f"{DATA_DIR}/Publication_Relationships_DOI.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                data['dois'][parts[0]] = parts[2]
    
    # Load author contributions - maps authors to publications they contributed to
    # TSV: author_id, predicate, pub_id (Column 0=author, Column 2=publication)
    # One publication can have multiple authors
    with open(f"{DATA_DIR}/Publication_Relationship_Author.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                pub = parts[2]
                if pub not in data['authors']:
                    data['authors'][pub] = []
                data['authors'][pub].append(parts[0])
    
    # Load submission information - who submitted each publication
    # TSV: pub_id, predicate, submitting_author_id
    with open(f"{DATA_DIR}/Publication_Relationship_SubmittedBy.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                data['submitted_by'][parts[0]] = parts[2]
    
    # Load Fields of Study - one publication can have multiple FOS
    # TSV: pub_id, predicate, field_of_study_string
    with open(f"{DATA_DIR}/Publication_Relationships_FOS.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                pub = parts[0]
                if pub not in data['fos']:
                    data['fos'][pub] = []
                data['fos'][pub].append(parts[2])
    
    # Load publication types (e.g., "Journal Article", "Conference Paper")
    # TSV: pub_id, predicate, publication_type
    with open(f"{DATA_DIR}/Publication_Relationship_PublicationType.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                data['pub_types'][parts[0]] = parts[2]
    
    # Load publication dates - can have multiple date types per publication
    # TSV: pub_id, date_predicate (dateOfPublication/dateOfSubmission/dateOfPost), date_value
    # Store as nested dict: {pub_id: {date_type: date_value}}
    with open(f"{DATA_DIR}/Publication_Relationships_Dates.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                pub = parts[0]
                pred = parts[1]
                date = parts[2]
                if pub not in data['dates']:
                    data['dates'][pub] = {}
                data['dates'][pub][pred] = date
    
    # Load journal volume numbers
    # TSV: pub_id, predicate, volume_number
    if os.path.exists(f"{DATA_DIR}/Publication_Relationships_VolumeNumber.tsv"):
        with open(f"{DATA_DIR}/Publication_Relationships_VolumeNumber.tsv", 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split('\t')
                if len(parts) >= 3:
                    data['volumes'][parts[0]] = parts[2]
    
    # Load journal issue numbers
    # TSV: pub_id, predicate, issue_number
    if os.path.exists(f"{DATA_DIR}/Publication_Relationship_IssueNumber.tsv"):
        with open(f"{DATA_DIR}/Publication_Relationship_IssueNumber.tsv", 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split('\t')
                if len(parts) >= 3:
                    data['issues'][parts[0]] = parts[2]
    
    # Load article numbers
    # TSV: pub_id, predicate, article_number
    if os.path.exists(f"{DATA_DIR}/Publication_Relationships_ArticleNumber.tsv"):
        with open(f"{DATA_DIR}/Publication_Relationships_ArticleNumber.tsv", 'r', encoding='utf-8') as f:
            for line in f:
                parts = line.strip().split('\t')
                if len(parts) >= 3:
                    data['articles'][parts[0]] = parts[2]
    
    # Load publication states (e.g., "published", "submitted")
    # TSV: pub_id, predicate, publication_state
    with open(f"{DATA_DIR}/Publication_Relationship_PubState.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) >= 3:
                data['pub_states'][parts[0]] = parts[2]
    
    # Load agent role data - links agents (people) to their roles and personal info
    # TSV: subject, predicate, object
    # Predicates include: performsRole, hasFirstName, hasFamilyName, hasEmailAddress
    with open(f"{DATA_DIR}/AgentRole_data.tsv", 'r', encoding='utf-8') as f:
        for line in f:
            parts = line.strip().split('\t')
            if len(parts) < 3:
                continue
            subj = parts[0]
            pred = parts[1]
            obj = parts[2]
            
            # Store all agent properties in nested dict
            if subj.startswith('Agent'):
                if subj not in data['agent_roles']:
                    data['agent_roles'][subj] = {}
                data['agent_roles'][subj][pred] = obj

def score_publication(pub):
    """Calculate completeness score for a publication.
    
    Higher scores indicate more complete data. Used for intelligent sampling
    to select publications with the most information for the RDF dataset.
    
    Args:
        pub: Publication ID string
    
    Returns:
        int: Completeness score (0-48 possible)
             - Title: +10
             - Abstract: +5
             - DOI: +5
             - Multiple authors: +10
             - Field of Study: +5
             - Publication type: +3
             - Dates: +3
             - Volume number: +2
    """
    score = 0
    if pub in data['titles']: score += 10
    if pub in data['abstracts']: score += 5
    if pub in data['dois']: score += 5
    if pub in data['authors'] and len(data['authors'][pub]) > 1: score += 10
    if pub in data['fos'] and len(data['fos'][pub]) > 0: score += 5
    if pub in data['pub_types']: score += 3
    if pub in data['dates']: score += 3
    if pub in data['volumes']: score += 2
    return score

def sample_publications():
    """Intelligently sample publications for the RDF dataset.
    
    Sampling strategy:
    1. Score all publications by completeness
    2. Select top-scored publications (2x target size)
    3. Group by Field of Study
    4. Distribute samples evenly across FOS groups (diversity)
    5. Fill remaining slots with highest-scored publications
    
    This ensures we get high-quality, diverse publications representing
    different research areas.
    
    Returns:
        list: SAMPLE_SIZE (150) publication IDs
    """
    # Score and sort all publications by completeness
    pub_scores = [(pub, score_publication(pub)) for pub in data['publication_entities']]
    pub_scores.sort(key=lambda x: x[1], reverse=True)
    
    # Get top 2x candidates for diversification
    top_pubs = [p[0] for p in pub_scores[:SAMPLE_SIZE*2]]
    
    # Group publications by their primary Field of Study
    fos_groups = defaultdict(list)
    for pub in top_pubs:
        fos_list = data['fos'].get(pub, ['Unknown'])
        fos = fos_list[0] if fos_list else 'Unknown'
        fos_groups[fos].append(pub)
    
    # Distribute samples evenly across FOS groups
    selected = []
    per_group = max(1, SAMPLE_SIZE // len(fos_groups))  # How many per group
    for group_pubs in fos_groups.values():
        selected.extend(group_pubs[:per_group])
    
    # Fill remaining slots with highest-scored unselected publications
    if len(selected) < SAMPLE_SIZE:
        remaining = [p for p in top_pubs if p not in selected]
        selected.extend(remaining[:SAMPLE_SIZE - len(selected)])
    
    return selected[:SAMPLE_SIZE]

def get_related_authors(pubs):
    """Find all authors related to the sampled publications.
    
    Includes both contributing authors and submitting authors for each
    publication in the sample.
    
    Args:
        pubs: List of publication IDs
    
    Returns:
        set: Unique author role IDs related to the publications
    """
    authors = set()
    for pub in pubs:
        # Add all contributing authors
        if pub in data['authors']:
            authors.update(data['authors'][pub])
        # Add submitting author
        if pub in data['submitted_by']:
            authors.add(data['submitted_by'][pub])
    return authors

def escape_string(s):
    """Escape special characters for RDF Turtle string literals.
    
    Escapes backslashes, quotes, and newlines to ensure valid Turtle syntax.
    Returns string wrapped in double quotes.
    
    Args:
        s: String to escape
    
    Returns:
        str: Escaped string wrapped in quotes (e.g., \"escaped text\")
    """
    s = str(s).replace('\\', '\\\\').replace('"', '\\"').replace('\n', '\\n').replace('\r', '\\r')
    return f'"{s}"'

def make_valid_uri(s):
    """Convert a string to a valid URI local name.
    
    Replaces problematic characters (spaces, dots, colons, slashes) with underscores
    and removes any non-alphanumeric characters except underscore.
    
    Args:
        s: String to convert (e.g., author ID, agent ID)
    
    Returns:
        str: Valid URI local name (e.g., "Author_123", "Agent_456")
    """
    # Replace special characters with underscores
    s = str(s).replace(' ', '_').replace('.', '_').replace('-', '_').replace(':', '_').replace('/', '_')
    # Keep only alphanumeric and underscore
    s = ''.join(c for c in s if c.isalnum() or c == '_')
    return s

def generate_rdf(pubs, authors):
    """Generate RDF Turtle format triples for sampled publications and authors.
    
    Creates RDF triples following the CoreScholar ontology with prefixes:
    - : (default) = http://example.org/coreScholar#
    - rdf: = http://www.w3.org/1999/02/22-rdf-syntax-ns#
    - xsd: = http://www.w3.org/2001/XMLSchema#
    
    Generates triples for:
    - Publications: type, title, abstract, DOI, FOS, dates, volume/issue, etc.
    - Authors: type declarations (Author, Role)
    - Agents: type, personal info (firstName, familyName, email)
    - Relationships: contributionBy, submittedBy, performsRole
    
    Args:
        pubs: List of publication IDs to include
        authors: Set of author role IDs to include
    
    Returns:
        str: Complete RDF Turtle document as multi-line string
    """
    lines = []
    
    # Add RDF namespace prefixes
    lines.append("@prefix : <http://example.org/coreScholar#> .")
    lines.append("@prefix rdf: <http://www.w3.org/1999/02/22-rdf-syntax-ns#> .")
    lines.append("@prefix xsd: <http://www.w3.org/2001/XMLSchema#> .")
    lines.append("")
    
    # Generate triples for each publication
    for pub in pubs:
        lines.append(f":{pub} rdf:type :Publication .")
        
        # Basic metadata
        if pub in data['titles']:
            lines.append(f":{pub} :hasTitle {escape_string(data['titles'][pub])} .")
        if pub in data['abstracts']:
            lines.append(f":{pub} :hasAbstract {escape_string(data['abstracts'][pub])} .")
        if pub in data['dois']:
            lines.append(f":{pub} :hasDOI {escape_string(data['dois'][pub])} .")
        
        # Field of Study (can have multiple)
        if pub in data['fos']:
            for fos_value in data['fos'][pub]:
                lines.append(f":{pub} :associatedFieldOfStudy {escape_string(fos_value)} .")
        
        # Publication type and state
        if pub in data['pub_types']:
            lines.append(f":{pub} :hasPublicationType {escape_string(data['pub_types'][pub])} .")
        if pub in data['pub_states']:
            lines.append(f":{pub} :publicationState {escape_string(data['pub_states'][pub])} .")
        
        # Journal identifiers (volume, issue, article numbers)
        if pub in data['volumes']:
            try:
                lines.append(f":{pub} :hasVolumeNumber {int(data['volumes'][pub])} .")
            except:
                pass  # Skip if not a valid integer
        if pub in data['issues']:
            try:
                lines.append(f":{pub} :hasIssueNumber {int(data['issues'][pub])} .")
            except:
                pass
        if pub in data['articles']:
            try:
                lines.append(f":{pub} :hasArticleNumber {int(data['articles'][pub])} .")
            except:
                pass
        
        # Publication dates (can have multiple types)
        if pub in data['dates']:
            for date_pred, date_val in data['dates'][pub].items():
                if date_pred == "dateOfPublication":
                    lines.append(f":{pub} :dateOfPublication {escape_string(date_val)}^^xsd:date .")
                elif date_pred == "dateOfSubmission":
                    lines.append(f":{pub} :dateOfSubmission {escape_string(date_val)}^^xsd:date .")
                elif date_pred == "dateOfPost":
                    lines.append(f":{pub} :dateOfPost {escape_string(date_val)}^^xsd:date .")
        
        # Author relationships
        if pub in data['submitted_by']:
            author_uri = make_valid_uri(data['submitted_by'][pub])
            lines.append(f":{pub} :submittedBy :{author_uri} .")
        if pub in data['authors']:
            for author in data['authors'][pub]:
                author_uri = make_valid_uri(author)
                lines.append(f":{pub} :contributionBy :{author_uri} .")
        
        lines.append("")  # Blank line between publications
    
    #Generate triples for each author and their associated agents
    for author in authors:
        author_uri = make_valid_uri(author)
        # Authors have dual type: both Author and Role
        lines.append(f":{author_uri} rdf:type :Author .")
        lines.append(f":{author_uri} rdf:type :Role .")
        
        # Find the agent (person) who performs this author role
        agent_id = None
        for agent, props in data['agent_roles'].items():
            if props.get('performsRole') == author:
                agent_id = agent
                break
        
        # If agent found, add agent triples with personal information
        if agent_id:
            agent_uri = make_valid_uri(agent_id)
            lines.append(f":{agent_uri} rdf:type :Agent .")
            lines.append(f":{agent_uri} :performsRole :{author_uri} .")
            
            # Add agent's personal details (firstName, familyName, email)
            agent_props = data['agent_roles'][agent_id]
            if 'hasFirstName' in agent_props:
                lines.append(f":{agent_uri} :hasFirstName {escape_string(agent_props['hasFirstName'])} .")
            if 'hasFamilyName' in agent_props:
                lines.append(f":{agent_uri} :hasFamilyName {escape_string(agent_props['hasFamilyName'])} .")
            if 'hasEmailAddress' in agent_props:
                lines.append(f":{agent_uri} :hasEmailAddress {escape_string(agent_props['hasEmailAddress'])} .")
        
        lines.append("")  # Blank line between authors
    
    return '\n'.join(lines)

# =============================================================================
# MAIN EXECUTION
# =============================================================================

print("Loading data...")
load_data()
print(f"Loaded {len(data['publication_entities'])} publications, {len(data['author_entities'])} authors")

print("Sampling publications intelligently...")
selected_pubs = sample_publications()
print(f"Selected {len(selected_pubs)} publications")

print("Finding related authors...")
related_authors = get_related_authors(selected_pubs)
print(f"Found {len(related_authors)} related authors")

print("Generating RDF...")
rdf_content = generate_rdf(selected_pubs, related_authors)

# Write RDF Turtle file
with open(OUTPUT_FILE, 'w', encoding='utf-8') as f:
    f.write(rdf_content)

# Print summary statistics
print(f"  Generated {OUTPUT_FILE}")
print(f"  Publications: {len(selected_pubs)}")
print(f"  Authors: {len(related_authors)}")
print(f"  Total triples: ~{len(rdf_content.split(chr(10)))}")
