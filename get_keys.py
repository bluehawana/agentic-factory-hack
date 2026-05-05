"""Extract Azure keys for the hackathon .env file"""
import subprocess
import json
import os

RG = "rg-agentic-factory-hackuser33"
AZ = r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\..\python.exe"
ENV_OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env")

def az(*args):
    result = subprocess.run([AZ, "-IBm", "azure.cli"] + list(args), capture_output=True, text=True)
    return result.stdout.strip()

def az_json(*args):
    out = az(*args)
    try:
        return json.loads(out)
    except:
        return None

print("Getting subscription ID...")
sub_id = az("account", "show", "--query", "id", "-o", "tsv")
print(f"  Subscription: {sub_id}")

print("Getting Cosmos DB...")
cosmos_name = az("cosmosdb", "list", "--resource-group", RG, "--query", "[0].name", "-o", "tsv")
cosmos_endpoint = az("cosmosdb", "show", "--name", cosmos_name, "--resource-group", RG, "--query", "documentEndpoint", "-o", "tsv")
cosmos_key = az("cosmosdb", "keys", "list", "--name", cosmos_name, "--resource-group", RG, "--query", "primaryMasterKey", "-o", "tsv")
print(f"  Cosmos: {cosmos_name}")

print("Getting Storage Account...")
storage_name = az("storage", "account", "list", "--resource-group", RG, "--query", "[0].name", "-o", "tsv")
storage_key = az("storage", "account", "keys", "list", "--account-name", storage_name, "--resource-group", RG, "--query", "[0].value", "-o", "tsv")
storage_conn = f"DefaultEndpointsProtocol=https;AccountName={storage_name};AccountKey={storage_key};EndpointSuffix=core.windows.net"
print(f"  Storage: {storage_name}")

print("Getting AI Foundry (Cognitive Services)...")
ai_hub_name = az("cognitiveservices", "account", "list", "--resource-group", RG, "--query", "[?kind=='AIServices'].name | [0]", "-o", "tsv")
ai_endpoint = az("cognitiveservices", "account", "show", "--name", ai_hub_name, "--resource-group", RG, "--query", "properties.endpoint", "-o", "tsv")
ai_key = az("cognitiveservices", "account", "keys", "list", "--name", ai_hub_name, "--resource-group", RG, "--query", "key1", "-o", "tsv")
print(f"  AI Hub: {ai_hub_name}")

print("Getting AI Foundry Project...")
ai_project_name = az("resource", "list", "--resource-group", RG, "--query", "[?contains(name, 'aiproject')].name | [0]", "-o", "tsv")
if not ai_project_name:
    ai_project_name = ai_hub_name.replace("-aifoundry-", "-aiproject-")
print(f"  AI Project: {ai_project_name}")

print("Getting Search Service...")
search_name = az("search", "service", "list", "--resource-group", RG, "--query", "[0].name", "-o", "tsv")
search_key = az("search", "admin-key", "show", "--resource-group", RG, "--service-name", search_name, "--query", "primaryKey", "-o", "tsv")
search_endpoint = f"https://{search_name}.search.windows.net"
print(f"  Search: {search_name}")

print("Getting API Management...")
apim_name = az("apim", "list", "--resource-group", RG, "--query", "[0].name", "-o", "tsv")
apim_gateway = az("apim", "show", "--name", apim_name, "--resource-group", RG, "--query", "gatewayUrl", "-o", "tsv")
# Get APIM subscription key via REST
token = az("account", "get-access-token", "--resource", "https://management.azure.com", "--query", "accessToken", "-o", "tsv")
import urllib.request
url = f"https://management.azure.com/subscriptions/{sub_id}/resourceGroups/{RG}/providers/Microsoft.ApiManagement/service/{apim_name}/subscriptions/master/listSecrets?api-version=2024-05-01"
req = urllib.request.Request(url, method="POST", data=b"", headers={"Authorization": f"Bearer {token}"})
try:
    resp = urllib.request.urlopen(req)
    apim_sub_key = json.loads(resp.read())["primaryKey"]
except Exception as e:
    apim_sub_key = ""
    print(f"  Warning: Could not get APIM key: {e}")
print(f"  APIM: {apim_name}")

print("Getting Log Analytics...")
la_name = az("monitor", "log-analytics", "workspace", "list", "--resource-group", RG, "--query", "[0].name", "-o", "tsv")
la_id = az("monitor", "log-analytics", "workspace", "show", "--resource-group", RG, "--workspace-name", la_name, "--query", "customerId", "-o", "tsv") if la_name else ""
print(f"  Log Analytics: {la_name}")

print("Getting Application Insights...")
appinsights_name = az("resource", "list", "--resource-group", RG, "--resource-type", "Microsoft.Insights/components", "--query", "[0].name", "-o", "tsv")
appinsights_key = az("resource", "show", "--resource-group", RG, "--name", appinsights_name, "--resource-type", "Microsoft.Insights/components", "--query", "properties.InstrumentationKey", "-o", "tsv") if appinsights_name else ""
appinsights_conn = az("resource", "show", "--resource-group", RG, "--name", appinsights_name, "--resource-type", "Microsoft.Insights/components", "--query", "properties.ConnectionString", "-o", "tsv") if appinsights_name else ""
print(f"  App Insights: {appinsights_name}")

print("Getting Container Registry...")
acr_name = az("acr", "list", "--resource-group", RG, "--query", "[0].name", "-o", "tsv")
acr_login = az("acr", "show", "--name", acr_name, "--resource-group", RG, "--query", "loginServer", "-o", "tsv") if acr_name else ""
acr_user = az("acr", "credential", "show", "--name", acr_name, "--query", "username", "-o", "tsv") if acr_name else ""
acr_pw = az("acr", "credential", "show", "--name", acr_name, "--query", "passwords[0].value", "-o", "tsv") if acr_name else ""
print(f"  ACR: {acr_name}")

# Construct IDs
ai_project_resource_id = f"/subscriptions/{sub_id}/resourceGroups/{RG}/providers/Microsoft.CognitiveServices/accounts/{ai_hub_name}/projects/{ai_project_name}"
ai_connection_id = f"/subscriptions/{sub_id}/resourceGroups/{RG}/providers/Microsoft.CognitiveServices/accounts/{ai_hub_name}/connections/{ai_hub_name}-aisearch"
ai_project_endpoint = f"https://{ai_hub_name}.services.ai.azure.com/api/projects/{ai_project_name}"
azure_openai_endpoint = f"https://{ai_hub_name}.openai.azure.com/"
ai_chat_endpoint = f"{ai_endpoint.rstrip('/')}/openai/deployments/gpt-4o-mini"

# Write .env
print(f"\nWriting .env to {ENV_OUT}...")
lines = [
    f'RESOURCE_GROUP="{RG}"',
    f'AZURE_SUBSCRIPTION_ID="{sub_id}"',
    f'AZURE_STORAGE_ACCOUNT_NAME="{storage_name}"',
    f'AZURE_STORAGE_ACCOUNT_KEY="{storage_key}"',
    f'AZURE_STORAGE_CONNECTION_STRING="{storage_conn}"',
    f'LOG_ANALYTICS_WORKSPACE_NAME="{la_name}"',
    f'LOG_ANALYTICS_WORKSPACE_ID="{la_id}"',
    f'SEARCH_SERVICE_NAME="{search_name}"',
    f'SEARCH_SERVICE_ENDPOINT="{search_endpoint}"',
    f'SEARCH_ADMIN_KEY="{search_key}"',
    f'AZURE_SEARCH_ENDPOINT="{search_endpoint}"',
    f'AZURE_SEARCH_API_KEY="{search_key}"',
    f'AI_FOUNDRY_HUB_NAME="{ai_hub_name}"',
    f'AI_FOUNDRY_PROJECT_NAME="{ai_project_name}"',
    f'AI_FOUNDRY_ENDPOINT="{ai_endpoint}"',
    f'AI_FOUNDRY_KEY="{ai_key}"',
    f'AZURE_OPENAI_CHAT_MODEL="gpt-4o-mini"',
    f'AZURE_AI_CHAT_KEY="{ai_key}"',
    f'AZURE_AI_CHAT_ENDPOINT="{ai_chat_endpoint}"',
    f'AZURE_AI_CHAT_MODEL=""',
    f'AZURE_AI_CHAT_MODEL_DEPLOYMENT_NAME="gpt-4o-mini"',
    f'AI_FOUNDRY_PROJECT_ENDPOINT="{ai_project_endpoint}"',
    f'AZURE_AI_PROJECT_ENDPOINT="{ai_project_endpoint}"',
    f'AZURE_AI_PROJECT_RESOURCE_ID="{ai_project_resource_id}"',
    f'AZURE_AI_CONNECTION_ID="{ai_connection_id}"',
    f'AZURE_AI_MODEL_DEPLOYMENT_NAME="gpt-4.1"',
    f'EMBEDDING_MODEL_DEPLOYMENT_NAME="text-embedding-3-large"',
    f'COSMOS_NAME="{cosmos_name}"',
    f'COSMOS_DATABASE_NAME="FactoryOpsDB"',
    f'COSMOS_ENDPOINT="{cosmos_endpoint}"',
    f'COSMOS_KEY="{cosmos_key}"',
    f'COSMOS_CONNECTION_STRING="AccountEndpoint={cosmos_endpoint};AccountKey={cosmos_key};"',
    f'APIM_NAME="{apim_name}"',
    f'APIM_GATEWAY_URL="{apim_gateway}"',
    f'APIM_SUBSCRIPTION_KEY="{apim_sub_key}"',
    f'ACR_NAME="{acr_name}"',
    f'ACR_USERNAME="{acr_user}"',
    f'ACR_PASSWORD="{acr_pw}"',
    f'ACR_LOGIN_SERVER="{acr_login}"',
    f'APPLICATION_INSIGHTS_INSTRUMENTATION_KEY="{appinsights_key}"',
    f'APPLICATION_INSIGHTS_CONNECTION_STRING="{appinsights_conn}"',
    f'APPLICATIONINSIGHTS_CONNECTION_STRING="{appinsights_conn}"',
    f'AZURE_OPENAI_SERVICE_NAME="{ai_hub_name}"',
    f'AZURE_OPENAI_ENDPOINT="{azure_openai_endpoint}"',
    f'AZURE_OPENAI_KEY="{ai_key}"',
    f'AZURE_OPENAI_DEPLOYMENT_NAME="gpt-4.1"',
    f'MODEL_DEPLOYMENT_NAME="gpt-4.1"',
]

with open(ENV_OUT, "w") as f:
    f.write("\n".join(lines) + "\n")

print("Done! .env file created successfully.")
print("\n=== Configuration Summary ===")
print(f"  Storage: {storage_name}")
print(f"  Cosmos DB: {cosmos_name}")
print(f"  AI Foundry Hub: {ai_hub_name}")
print(f"  AI Foundry Project: {ai_project_name}")
print(f"  Search: {search_name}")
print(f"  APIM: {apim_name}")
print(f"  ACR: {acr_name}")
print(f"  App Insights: {appinsights_name}")
