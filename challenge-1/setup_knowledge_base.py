"""Create knowledge source + knowledge base for Fault Diagnosis Agent (Challenge 1 Task 3)."""
import os, requests, truststore
truststore.inject_into_ssl()

from dotenv import load_dotenv
load_dotenv(override=True)

from azure.core.credentials import AzureKeyCredential
from azure.search.documents.indexes import SearchIndexClient
from azure.search.documents.indexes.models import (
    AzureBlobKnowledgeSource,
    AzureBlobKnowledgeSourceParameters,
    AzureOpenAIVectorizerParameters,
    KnowledgeBase,
    KnowledgeBaseAzureOpenAIModel,
    KnowledgeRetrievalLowReasoningEffort,
    KnowledgeRetrievalOutputMode,
    KnowledgeSourceAzureOpenAIVectorizer,
    KnowledgeSourceContentExtractionMode,
    KnowledgeSourceIngestionParameters,
    KnowledgeSourceReference,
)
from azure.identity import DefaultAzureCredential, get_bearer_token_provider

# Configuration
storage_connection_string = os.environ["AZURE_STORAGE_CONNECTION_STRING"]
search_endpoint = os.environ["SEARCH_SERVICE_ENDPOINT"]
search_key = os.environ["SEARCH_ADMIN_KEY"]
model_deployment_name = os.environ["MODEL_DEPLOYMENT_NAME"]
embedding_model_deployment_name = os.environ["EMBEDDING_MODEL_DEPLOYMENT_NAME"]
openai_endpoint = os.environ["AZURE_OPENAI_ENDPOINT"]
openai_key = os.environ["AZURE_OPENAI_KEY"]
knowledge_source_name = "machine-wiki-blob-ks"
knowledge_base_name = "machine-kb"
project_resource_id = os.environ["AZURE_AI_PROJECT_RESOURCE_ID"]

# Step 1: Create knowledge source
print("Creating knowledge source...")
index_client = SearchIndexClient(endpoint=search_endpoint, credential=AzureKeyCredential(search_key))

knowledge_source = AzureBlobKnowledgeSource(
    name=knowledge_source_name,
    description="This knowledge source pulls from a blob storage container.",
    azure_blob_parameters=AzureBlobKnowledgeSourceParameters(
        connection_string=storage_connection_string,
        container_name="machine-wiki",
        ingestion_parameters=KnowledgeSourceIngestionParameters(
            chat_completion_model=KnowledgeBaseAzureOpenAIModel(
                azure_open_ai_parameters=AzureOpenAIVectorizerParameters(
                    resource_url=openai_endpoint,
                    deployment_name=model_deployment_name,
                    api_key=openai_key,
                    model_name=model_deployment_name
                )
            ),
            embedding_model=KnowledgeSourceAzureOpenAIVectorizer(
                azure_open_ai_parameters=AzureOpenAIVectorizerParameters(
                    resource_url=openai_endpoint,
                    deployment_name=embedding_model_deployment_name,
                    api_key=openai_key,
                    model_name=embedding_model_deployment_name
                )
            ),
            content_extraction_mode=KnowledgeSourceContentExtractionMode.MINIMAL,
        )
    )
)

index_client.create_or_update_knowledge_source(knowledge_source)
print(f"✅ Knowledge source '{knowledge_source_name}' created")

# Step 2: Create knowledge base
print("Creating knowledge base...")
aoai_params = AzureOpenAIVectorizerParameters(
    resource_url=openai_endpoint,
    api_key=openai_key,
    deployment_name=model_deployment_name,
    model_name=model_deployment_name,
)

knowledge_base = KnowledgeBase(
    name=knowledge_base_name,
    description="This knowledge base handles questions about common issues with manufacturing machines",
    retrieval_instructions=f"Use the {knowledge_source_name} to query potential root causes for problems by machine type",
    answer_instructions="Provide a single sentence for the likely cause of the issue based on the retrieved documents.",
    output_mode=KnowledgeRetrievalOutputMode.ANSWER_SYNTHESIS,
    knowledge_sources=[KnowledgeSourceReference(name=knowledge_source_name)],
    models=[KnowledgeBaseAzureOpenAIModel(azure_open_ai_parameters=aoai_params)],
    retrieval_reasoning_effort=KnowledgeRetrievalLowReasoningEffort,
)

index_client.create_or_update_knowledge_base(knowledge_base)
print(f"✅ Knowledge base '{knowledge_base_name}' created")

# Step 3: Create project connection for the knowledge base MCP
print("Creating project connection for knowledge base MCP...")
credential = DefaultAzureCredential()
mcp_endpoint = f"{search_endpoint}knowledgebases/{knowledge_base_name}/mcp?api-version=2025-11-01-preview"
project_connection_name = "machine-wiki-connection"

bearer_token_provider = get_bearer_token_provider(credential, "https://management.azure.com/.default")
headers = {"Authorization": f"Bearer {bearer_token_provider()}"}

response = requests.put(
    f"https://management.azure.com{project_resource_id}/connections/{project_connection_name}?api-version=2025-10-01-preview",
    headers=headers,
    json={
        "name": project_connection_name,
        "type": "Microsoft.MachineLearningServices/workspaces/connections",
        "properties": {
            "authType": "ProjectManagedIdentity",
            "category": "RemoteTool",
            "target": mcp_endpoint,
            "isSharedToAll": True,
            "audience": "https://search.azure.com/",
            "metadata": {"ApiType": "Azure"}
        }
    }
)
response.raise_for_status()
print(f"✅ Project connection '{project_connection_name}' created")
print("\n✅ Knowledge base setup complete!")
