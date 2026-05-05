"""Seed Cosmos DB + Blob Storage for the hackathon (Windows-compatible)."""
import json, os, glob
from pathlib import Path

# Load .env
ROOT = Path(__file__).parent
env_file = ROOT / ".env"
for line in env_file.read_text().splitlines():
    line = line.strip()
    if line and not line.startswith("#") and "=" in line:
        k, v = line.split("=", 1)
        os.environ[k] = v.strip('"')

from azure.cosmos import CosmosClient, PartitionKey
from azure.storage.blob import BlobServiceClient, ContentSettings

# --- COSMOS DB SEEDING ---
print("=" * 60)
print("COSMOS DB SEEDING")
print("=" * 60)

cosmos_client = CosmosClient(os.environ["COSMOS_ENDPOINT"], os.environ["COSMOS_KEY"])
db = cosmos_client.create_database_if_not_exists("FactoryOpsDB")
print(f"✅ Database 'FactoryOpsDB' ready")

containers_config = {
    "Machines": "/type",
    "Thresholds": "/machineType",
    "Telemetry": "/machineId",
    "KnowledgeBase": "/machineType",
    "PartsInventory": "/category",
    "Technicians": "/department",
    "WorkOrders": "/status",
    "MaintenanceHistory": "/machineId",
    "MaintenanceWindows": "/isAvailable",
    "Suppliers": "/category",
}

data_mappings = {
    "Machines": "machines.json",
    "Thresholds": "thresholds.json",
    "Telemetry": "telemetry-samples.json",
    "KnowledgeBase": "knowledge-base.json",
    "PartsInventory": "parts-inventory.json",
    "Technicians": "technicians.json",
    "WorkOrders": "work-orders.json",
    "MaintenanceHistory": "maintenance-history.json",
    "MaintenanceWindows": "maintenance-windows.json",
    "Suppliers": "suppliers.json",
}

data_dir = ROOT / "challenge-0" / "data"

for name, pk in containers_config.items():
    container = db.create_container_if_not_exists(id=name, partition_key=PartitionKey(path=pk))
    print(f"  Container '{name}' ready")
    
    fname = data_mappings.get(name)
    if not fname:
        continue
    fpath = data_dir / fname
    if not fpath.exists():
        print(f"  ⚠️ File not found: {fpath}")
        continue
    
    data = json.loads(fpath.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        data = [data]
    
    ok = 0
    for item in data:
        if "id" not in item:
            continue
        try:
            container.create_item(body=item)
            ok += 1
        except Exception as e:
            if "Conflict" in str(e):
                ok += 1  # already exists
            else:
                print(f"    ⚠️ {e}")
    print(f"  ✅ {ok}/{len(data)} items in '{name}'")

# --- BLOB STORAGE SEEDING ---
print("\n" + "=" * 60)
print("BLOB STORAGE SEEDING (kb-wiki)")
print("=" * 60)

blob_client = BlobServiceClient.from_connection_string(os.environ["AZURE_STORAGE_CONNECTION_STRING"])
container_client = blob_client.get_container_client("machine-wiki")
try:
    container_client.create_container()
    print("✅ Created container 'machine-wiki'")
except Exception as e:
    if "ContainerAlreadyExists" in str(e) or "409" in str(e):
        print("ℹ️  Container 'machine-wiki' already exists")
    else:
        print(f"⚠️ {e}")

wiki_dir = data_dir / "kb-wiki"
for md_file in wiki_dir.glob("*.md"):
    with open(md_file, "rb") as f:
        container_client.upload_blob(
            name=md_file.name, data=f, overwrite=True,
            content_settings=ContentSettings(content_type="text/markdown; charset=utf-8")
        )
    print(f"  ✅ Uploaded {md_file.name}")

print("\n✅ ALL DATA SEEDING COMPLETE!")
