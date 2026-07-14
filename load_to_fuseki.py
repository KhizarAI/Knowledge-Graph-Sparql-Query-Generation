"""Setup Apache Jena Fuseki dataset and load RDF data for SPARQL querying.

This script:
1. Creates a TDB2 dataset in Fuseki (http://localhost:3030/corescholar)
2. Uploads the ontology schema (ontology.ttl)
3. Uploads the instance data (instances.ttl)
4. Validates setup with a test SPARQL query

Prerequisite: Fuseki server must be running on http://localhost:3030
"""

import requests
import sys

# Configuration
FUSEKI_URL = "http://localhost:3030"  # Fuseki server base URL
DATASET_NAME = "corescholar"  # Name of the dataset to create
ONTOLOGY_FILE = "ontology.ttl"
INSTANCES_FILE = "instances.ttl"

def create_dataset():
    """Create a new TDB2 dataset in Fuseki.
    
    Sends POST request to Fuseki's admin API to create a persistent
    dataset backed by TDB2 storage engine. If dataset already exists
    (HTTP 409), treats it as success.
    
    Returns:
        bool: True if created or already exists, False on error
    """
    # Admin API endpoint for dataset management
    url = f"{FUSEKI_URL}/$/datasets"
    
    # Dataset configuration for TDB2 (persistent storage)
    data = {
        "dbName": DATASET_NAME,
        "dbType": "tdb2"  # TDB2 is the newer, more efficient storage engine
    }
    
    # Send POST request to create dataset
    response = requests.post(url, data=data)
    
    # Check HTTP status codes
    if response.status_code in [200, 409]:  # 200 = created, 409 = already exists
        print(f"✓ Dataset '{DATASET_NAME}' ready")
        return True
    else:
        print(f"✗ Failed to create dataset: {response.status_code}")
        return False

def upload_file(filepath, graph=None):
    """Upload an RDF Turtle file to the Fuseki dataset.
    
    Reads the .ttl file and uploads it to Fuseki via HTTP POST.
    Can upload to default graph or a named graph.
    
    Args:
        filepath: Path to .ttl file to upload
        graph: Named graph URI (None = default graph)
    
    Returns:
        bool: True if uploaded successfully, False otherwise
    """
    # Construct data upload URL
    url = f"{FUSEKI_URL}/{DATASET_NAME}/data"
    if graph:
        # Named graph - specify 'graph' parameter
        url += f"?graph={graph}"
    
    # Read and upload the Turtle file
    with open(filepath, 'rb') as f:
        headers = {'Content-Type': 'text/turtle'}  # Turtle format
        response = requests.post(url, data=f, headers=headers)
    
    # Check HTTP status
    if response.status_code in [200, 201, 204]:  # Success codes
        print(f"✓ Uploaded {filepath}")
        return True
    else:
        print(f"✗ Failed to upload {filepath}: {response.status_code}")
        return False

def test_query():
    """Test the Fuseki setup with a SPARQL query.
    
    Executes a COUNT query to verify:
    1. Dataset is accessible
    2. Data was loaded successfully
    3. SPARQL endpoint is working
    
    Returns:
        bool: True if query succeeds, False otherwise
    """
    # SPARQL endpoint URL
    url = f"{FUSEKI_URL}/{DATASET_NAME}/query"
    
    # Test query - count publications to verify data loaded
    query = """
    PREFIX : <http://example.org/coreScholar#>
    SELECT (COUNT(?pub) AS ?count) WHERE {
        ?pub a :Publication .
    }
    """
    
    # Execute SPARQL query via HTTP POST
    response = requests.post(url, data={'query': query})
    
    # Check if query succeeded
    if response.status_code == 200:
        # Parse JSON result and extract count
        result = response.json()
        count = result['results']['bindings'][0]['count']['value']
        print(f"✓ SPARQL test successful: {count} publications loaded")
        return True
    else:
        print(f"✗ SPARQL test failed: {response.status_code}")
        return False

# =============================================================================
# MAIN EXECUTION
# =============================================================================

print("Setting up Fuseki dataset...")

# Step 1: Create dataset
if create_dataset():
    # Step 2: Upload ontology (schema)
    print("\nUploading ontology...")
    upload_file(ONTOLOGY_FILE)
    
    # Step 3: Upload instance data (publications, authors, agents)
    print("Uploading instance data...")
    upload_file(INSTANCES_FILE)
    
    # Step 4: Validate with test query
    print("\nTesting SPARQL endpoint...")
    test_query()
    
    # Success! Print access information
    print(f"\n✓ Setup complete!")
    print(f"SPARQL endpoint: {FUSEKI_URL}/{DATASET_NAME}/query")
    print(f"SPARQL update: {FUSEKI_URL}/{DATASET_NAME}/update")
    print(f"Web UI: {FUSEKI_URL}")
