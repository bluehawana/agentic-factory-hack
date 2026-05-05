"""Check and create APIM APIs using REST API directly with az token."""
import requests, json, sys, os, subprocess, warnings
warnings.filterwarnings("ignore")

def get_token():
    result = subprocess.run(
        [r"C:\Program Files\Microsoft SDKs\Azure\CLI2\wbin\..\python.exe", "-IBm", "azure.cli",
         "account", "get-access-token", "--resource", "https://management.azure.com", "--query", "accessToken", "-o", "tsv"],
        capture_output=True, text=True)
    return result.stdout.strip()

token = get_token()
sub_id = "cdff21fc-2826-4900-b8f9-433640e75fa5"
rg = "rg-agentic-factory-hackuser33"
service = "msagthack-apim-kva4qdhb43s5s"
cosmos_host = "msagthack-cosmos-kva4qdhb43s5s.documents.azure.com"
cosmos_endpoint = f"https://{cosmos_host}/"
resource_attr = f"https://{cosmos_host}"

base = f"https://management.azure.com/subscriptions/{sub_id}/resourceGroups/{rg}/providers/Microsoft.ApiManagement/service/{service}"
headers = {"Authorization": f"Bearer {token}", "Content-Type": "application/json"}
api_version = "api-version=2024-05-01"

# Check existing APIs
r = requests.get(f"{base}/apis?{api_version}", headers=headers, verify=False)
print(f"List APIs status: {r.status_code}")
if r.status_code == 200:
    apis = [a["name"] for a in r.json().get("value", [])]
    print(f"Existing APIs: {apis}")

def policy_query_all(collection):
    return f"""<policies>
    <inbound>
        <base />
        <set-variable name="requestDateString" value="@(DateTime.UtcNow.ToString(&quot;r&quot;))" />
        <authentication-managed-identity resource="{resource_attr}" output-token-variable-name="msi-access-token" ignore-error="false" />
        <send-request mode="new" response-variable-name="cosmosResponse" timeout="30">
            <set-url>@("{cosmos_endpoint}" + "dbs/FactoryOpsDB/colls/{collection}/docs")</set-url>
            <set-method>POST</set-method>
            <set-header name="Authorization" exists-action="override"><value>@("type=aad&amp;ver=1.0&amp;sig=" + (string)context.Variables["msi-access-token"])</value></set-header>
            <set-header name="x-ms-date" exists-action="override"><value>@(context.Variables.GetValueOrDefault&lt;string&gt;("requestDateString"))</value></set-header>
            <set-header name="x-ms-version" exists-action="override"><value>2018-12-31</value></set-header>
            <set-header name="x-ms-documentdb-isquery" exists-action="override"><value>true</value></set-header>
            <set-header name="x-ms-documentdb-query-enablecrosspartition" exists-action="override"><value>true</value></set-header>
            <set-header name="Content-Type" exists-action="override"><value>application/query+json</value></set-header>
            <set-header name="Accept" exists-action="override"><value>application/json</value></set-header>
            <set-body>@{{
                return JsonConvert.SerializeObject(new {{
                    query = "SELECT * FROM c",
                    parameters = new object[0]
                }});
            }}</set-body>
        </send-request>
        <choose>
            <when condition="@(((IResponse)context.Variables[&quot;cosmosResponse&quot;]).StatusCode == 200)">
                <return-response>
                    <set-status code="200" reason="OK" />
                    <set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>
                    <set-body>@{{
                        var response = ((IResponse)context.Variables["cosmosResponse"]).Body.As&lt;JObject&gt;();
                        return response["Documents"].ToString();
                    }}</set-body>
                </return-response>
            </when>
            <otherwise>
                <return-response>
                    <set-status code="502" reason="Cosmos DB Query Failed" />
                    <set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>
                    <set-body>@{{ return ((IResponse)context.Variables["cosmosResponse"]).Body.As&lt;string&gt;(); }}</set-body>
                </return-response>
            </otherwise>
        </choose>
    </inbound>
    <backend><base /></backend>
    <outbound><base /></outbound>
    <on-error><base /></on-error>
</policies>"""

def policy_query_by_id(collection, param_name, field):
    return f"""<policies>
    <inbound>
        <base />
        <set-variable name="requestDateString" value="@(DateTime.UtcNow.ToString(&quot;r&quot;))" />
        <authentication-managed-identity resource="{resource_attr}" output-token-variable-name="msi-access-token" ignore-error="false" />
        <set-variable name="{param_name}" value="@(context.Request.MatchedParameters[&quot;{param_name}&quot;])" />
        <send-request mode="new" response-variable-name="cosmosResponse" timeout="30">
            <set-url>@("{cosmos_endpoint}" + "dbs/FactoryOpsDB/colls/{collection}/docs")</set-url>
            <set-method>POST</set-method>
            <set-header name="Authorization" exists-action="override"><value>@("type=aad&amp;ver=1.0&amp;sig=" + (string)context.Variables["msi-access-token"])</value></set-header>
            <set-header name="x-ms-date" exists-action="override"><value>@(context.Variables.GetValueOrDefault&lt;string&gt;("requestDateString"))</value></set-header>
            <set-header name="x-ms-version" exists-action="override"><value>2018-12-31</value></set-header>
            <set-header name="x-ms-documentdb-isquery" exists-action="override"><value>true</value></set-header>
            <set-header name="x-ms-documentdb-query-enablecrosspartition" exists-action="override"><value>true</value></set-header>
            <set-header name="Content-Type" exists-action="override"><value>application/query+json</value></set-header>
            <set-header name="Accept" exists-action="override"><value>application/json</value></set-header>
            <set-body>@{{
                string v = context.Variables["{param_name}"] as string;
                return JsonConvert.SerializeObject(new {{
                    query = "SELECT * FROM c WHERE c.{field} = @{param_name}",
                    parameters = new object[] {{ new {{ name = "@{param_name}", value = v }} }}
                }});
            }}</set-body>
        </send-request>
        <choose>
            <when condition="@(((IResponse)context.Variables[&quot;cosmosResponse&quot;]).StatusCode == 200)">
                <return-response>
                    <set-status code="200" reason="OK" />
                    <set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>
                    <set-body>@{{
                        var response = ((IResponse)context.Variables["cosmosResponse"]).Body.As&lt;JObject&gt;();
                        var docs = response["Documents"] as JArray;
                        return docs.Count > 0 ? docs[0].ToString() : JsonConvert.SerializeObject(new {{ error = "not found" }});
                    }}</set-body>
                </return-response>
            </when>
            <otherwise>
                <return-response>
                    <set-status code="502" reason="Cosmos DB Query Failed" />
                    <set-header name="Content-Type" exists-action="override"><value>application/json</value></set-header>
                    <set-body>@{{ return ((IResponse)context.Variables["cosmosResponse"]).Body.As&lt;string&gt;(); }}</set-body>
                </return-response>
            </otherwise>
        </choose>
    </inbound>
    <backend><base /></backend>
    <outbound><base /></outbound>
    <on-error><base /></on-error>
</policies>"""

def put(path, body):
    r = requests.put(f"{base}{path}?{api_version}", headers=headers, json=body, verify=False)
    if r.status_code in (200, 201, 202):
        print(f"  OK: {path}")
    else:
        print(f"  FAIL ({r.status_code}): {path} - {r.text[:200]}")
    return r

# Create Machine API
print("\nCreating Machine API...")
put("/apis/machine-api", {
    "properties": {
        "displayName": "Machine API",
        "description": "Machines via Cosmos DB (APIM Managed Identity)",
        "path": "machine",
        "protocols": ["https"],
        "subscriptionRequired": True
    }
})

print("Creating List Machines operation...")
put("/apis/machine-api/operations/list-machines", {
    "properties": {
        "displayName": "List Machines",
        "description": "Retrieves all machines from the factory operations database.",
        "method": "GET",
        "urlTemplate": "/",
        "templateParameters": [],
        "responses": [{"statusCode": 200, "description": "OK"}]
    }
})

put("/apis/machine-api/operations/list-machines/policies/policy", {
    "properties": {"value": policy_query_all("Machines"), "format": "rawxml"}
})

print("Creating Get Machine operation...")
put("/apis/machine-api/operations/get-machine", {
    "properties": {
        "displayName": "Get Machine",
        "description": "Retrieves a specific machine by its unique identifier.",
        "method": "GET",
        "urlTemplate": "/{id}",
        "templateParameters": [{"name": "id", "type": "string", "required": True}],
        "responses": [{"statusCode": 200, "description": "OK"}, {"statusCode": 404, "description": "Not Found"}]
    }
})

put("/apis/machine-api/operations/get-machine/policies/policy", {
    "properties": {"value": policy_query_by_id("Machines", "id", "id"), "format": "rawxml"}
})

# Create Maintenance API
print("\nCreating Maintenance API...")
put("/apis/maintenance-api", {
    "properties": {
        "displayName": "Maintenance API",
        "description": "Thresholds via Cosmos DB (APIM Managed Identity)",
        "path": "maintenance",
        "protocols": ["https"],
        "subscriptionRequired": True
    }
})

print("Creating List Thresholds operation...")
put("/apis/maintenance-api/operations/list-thresholds", {
    "properties": {
        "displayName": "List Thresholds",
        "description": "Retrieves all operational thresholds for factory equipment.",
        "method": "GET",
        "urlTemplate": "/",
        "templateParameters": [],
        "responses": [{"statusCode": 200, "description": "OK"}]
    }
})

put("/apis/maintenance-api/operations/list-thresholds/policies/policy", {
    "properties": {"value": policy_query_all("Thresholds"), "format": "rawxml"}
})

print("Creating Get Threshold operation...")
put("/apis/maintenance-api/operations/get-threshold", {
    "properties": {
        "displayName": "Get Threshold",
        "description": "Retrieves operational thresholds for a specific machine type.",
        "method": "GET",
        "urlTemplate": "/{machineType}",
        "templateParameters": [{"name": "machineType", "type": "string", "required": True}],
        "responses": [{"statusCode": 200, "description": "OK"}, {"statusCode": 404, "description": "Not Found"}]
    }
})

put("/apis/maintenance-api/operations/get-threshold/policies/policy", {
    "properties": {"value": policy_query_by_id("Thresholds", "machineType", "machineType"), "format": "rawxml"}
})

print("\nDone! All APIM APIs created.")
