"""Seed APIM APIs for Machine and Maintenance endpoints."""
import os
from urllib.parse import urlparse
from dotenv import load_dotenv

# Load .env from repo root
load_dotenv(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".env"))

from azure.identity import AzureCliCredential
from azure.mgmt.apimanagement import ApiManagementClient
from azure.mgmt.apimanagement.models import (
    ApiCreateOrUpdateParameter, OperationContract, ParameterContract,
    Protocol, PolicyContract, ResponseContract,
)

sub_id = os.environ["AZURE_SUBSCRIPTION_ID"]
rg = os.environ["RESOURCE_GROUP"]
service = os.environ["APIM_NAME"]
cosmos_endpoint_raw = os.environ["COSMOS_ENDPOINT"]

parsed = urlparse(cosmos_endpoint_raw)
cosmos_endpoint = f"{parsed.scheme}://{parsed.hostname}/"
resource_attr = f"{parsed.scheme}://{parsed.hostname}"

cred = AzureCliCredential()
client = ApiManagementClient(cred, sub_id)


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


def create_api(api_id, display_name, description, path):
    client.api.begin_create_or_update(rg, service, api_id,
        ApiCreateOrUpdateParameter(display_name=display_name, description=description,
            path=path, protocols=[Protocol.HTTPS], subscription_required=True)).result()


print("Creating Machine API...")
create_api("machine-api", "Machine API", "Machines via Cosmos DB", "machine")

client.api_operation.create_or_update(rg, service, "machine-api", "list-machines",
    OperationContract(display_name="List Machines", description="Retrieves all machines",
        method="GET", url_template="/", template_parameters=[],
        responses=[ResponseContract(status_code=200, description="OK")]))
client.api_operation_policy.create_or_update(rg, service, "machine-api", "list-machines", "policy",
    parameters=PolicyContract(value=policy_query_all("Machines"), format="rawxml"))

client.api_operation.create_or_update(rg, service, "machine-api", "get-machine",
    OperationContract(display_name="Get Machine", description="Retrieves a specific machine by ID",
        method="GET", url_template="/{id}",
        template_parameters=[ParameterContract(name="id", type="string", required=True)],
        responses=[ResponseContract(status_code=200, description="OK"),
                   ResponseContract(status_code=404, description="Not Found")]))
client.api_operation_policy.create_or_update(rg, service, "machine-api", "get-machine", "policy",
    parameters=PolicyContract(value=policy_query_by_id("Machines", "id", "id"), format="rawxml"))
print("Machine API done!")

print("Creating Maintenance API...")
create_api("maintenance-api", "Maintenance API", "Thresholds via Cosmos DB", "maintenance")

client.api_operation.create_or_update(rg, service, "maintenance-api", "list-thresholds",
    OperationContract(display_name="List Thresholds", description="Retrieves all thresholds",
        method="GET", url_template="/", template_parameters=[],
        responses=[ResponseContract(status_code=200, description="OK")]))
client.api_operation_policy.create_or_update(rg, service, "maintenance-api", "list-thresholds", "policy",
    parameters=PolicyContract(value=policy_query_all("Thresholds"), format="rawxml"))

client.api_operation.create_or_update(rg, service, "maintenance-api", "get-threshold",
    OperationContract(display_name="Get Threshold", description="Retrieves thresholds for a machine type",
        method="GET", url_template="/{machineType}",
        template_parameters=[ParameterContract(name="machineType", type="string", required=True)],
        responses=[ResponseContract(status_code=200, description="OK"),
                   ResponseContract(status_code=404, description="Not Found")]))
client.api_operation_policy.create_or_update(rg, service, "maintenance-api", "get-threshold", "policy",
    parameters=PolicyContract(value=policy_query_by_id("Thresholds", "machineType", "machineType"), format="rawxml"))
print("Maintenance API done!")
print("All APIM APIs seeded!")
