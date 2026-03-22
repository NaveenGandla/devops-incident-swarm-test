"""Azure AI Search indexing and retrieval for runbook RAG."""

import hashlib
import logging
import os
from pathlib import Path

from azure.core.credentials import AzureKeyCredential

from core.config import get_env, get_tool_config

logger = logging.getLogger(__name__)


def _get_search_credential():
    """Get credential for Azure AI Search.

    Uses API key (AZURE_SEARCH_ADMIN_KEY) if available — required for free tier.
    Falls back to DefaultAzureCredential for basic/standard tiers with RBAC.
    """
    api_key = os.getenv("AZURE_SEARCH_ADMIN_KEY")
    if api_key:
        return AzureKeyCredential(api_key)

    from azure.identity import DefaultAzureCredential
    return DefaultAzureCredential()


def _chunk_text(text: str, chunk_size: int = 500, overlap: int = 50) -> list[str]:
    """Split text into overlapping chunks by approximate token count (words)."""
    words = text.split()
    chunks = []
    start = 0
    while start < len(words):
        end = start + chunk_size
        chunk = " ".join(words[start:end])
        chunks.append(chunk)
        start = end - overlap
    return chunks


def _get_search_client():
    """Create an Azure AI Search SearchClient."""
    from azure.search.documents import SearchClient

    endpoint = get_env("AZURE_SEARCH_ENDPOINT")
    index_name = os.getenv(
        "AZURE_SEARCH_INDEX_NAME",
        get_tool_config("search").get("index_name", "runbooks"),
    )
    return SearchClient(
        endpoint=endpoint, index_name=index_name, credential=_get_search_credential()
    )


def _get_index_client():
    """Create an Azure AI Search SearchIndexClient."""
    from azure.search.documents.indexes import SearchIndexClient

    endpoint = get_env("AZURE_SEARCH_ENDPOINT")
    return SearchIndexClient(endpoint=endpoint, credential=_get_search_credential())


def create_search_index(index_name: str = "runbooks") -> None:
    """Create or update the Azure AI Search index for runbooks."""
    from azure.search.documents.indexes.models import (
        SearchField,
        SearchFieldDataType,
        SearchIndex,
        SemanticConfiguration,
        SemanticField,
        SemanticPrioritizedFields,
        SemanticSearch,
        VectorSearch,
        VectorSearchProfile,
        HnswAlgorithmConfiguration,
        SearchableField,
        SimpleField,
    )

    index = SearchIndex(
        name=index_name,
        fields=[
            SimpleField(
                name="id",
                type=SearchFieldDataType.String,
                key=True,
                filterable=True,
            ),
            SearchableField(
                name="content",
                type=SearchFieldDataType.String,
                analyzer_name="en.microsoft",
            ),
            SearchableField(
                name="title",
                type=SearchFieldDataType.String,
                analyzer_name="en.microsoft",
            ),
            SimpleField(
                name="source_file",
                type=SearchFieldDataType.String,
                filterable=True,
            ),
            SearchField(
                name="content_vector",
                type=SearchFieldDataType.Collection(SearchFieldDataType.Single),
                searchable=True,
                vector_search_dimensions=1536,
                vector_search_profile_name="runbooks-vector-profile",
            ),
        ],
        vector_search=VectorSearch(
            profiles=[
                VectorSearchProfile(
                    name="runbooks-vector-profile",
                    algorithm_configuration_name="runbooks-hnsw",
                )
            ],
            algorithms=[HnswAlgorithmConfiguration(name="runbooks-hnsw")],
        ),
        semantic_search=SemanticSearch(
            configurations=[
                SemanticConfiguration(
                    name="runbooks-semantic",
                    prioritized_fields=SemanticPrioritizedFields(
                        title_field=SemanticField(field_name="title"),
                        content_fields=[SemanticField(field_name="content")],
                    ),
                )
            ]
        ),
    )

    client = _get_index_client()
    client.create_or_update_index(index)
    logger.info("Search index '%s' created/updated", index_name)


def index_runbooks(runbook_dir: str | Path, index_name: str = "runbooks") -> int:
    """Read markdown runbooks, chunk, embed, and upload to Azure AI Search.

    Returns the number of documents indexed.
    """
    from langchain_openai import AzureOpenAIEmbeddings

    runbook_path = Path(runbook_dir)
    if not runbook_path.exists():
        raise FileNotFoundError(f"Runbook directory not found: {runbook_path}")

    # Set up embeddings — use API key if available, otherwise DefaultAzureCredential
    endpoint = get_env("AZURE_OPENAI_ENDPOINT")
    api_key = os.getenv("AZURE_OPENAI_API_KEY")

    if api_key:
        embeddings = AzureOpenAIEmbeddings(
            azure_endpoint=endpoint,
            azure_deployment="text-embedding-ada-002",
            api_key=api_key,
        )
    else:
        from azure.identity import DefaultAzureCredential, get_bearer_token_provider

        credential = DefaultAzureCredential()
        token_provider = get_bearer_token_provider(
            credential, "https://cognitiveservices.azure.com/.default"
        )
        embeddings = AzureOpenAIEmbeddings(
            azure_endpoint=endpoint,
            azure_deployment="text-embedding-ada-002",
            azure_ad_token_provider=token_provider,
        )

    # Create index
    create_search_index(index_name)

    # Process runbooks
    documents = []
    for md_file in sorted(runbook_path.glob("*.md")):
        title = md_file.stem.replace("_", " ").title()
        content = md_file.read_text(encoding="utf-8")
        chunks = _chunk_text(content)

        for i, chunk in enumerate(chunks):
            doc_id = hashlib.md5(
                f"{md_file.name}:{i}".encode()
            ).hexdigest()
            vector = embeddings.embed_query(chunk)
            documents.append({
                "id": doc_id,
                "content": chunk,
                "title": title,
                "source_file": md_file.name,
                "content_vector": vector,
            })

    if not documents:
        logger.warning("No runbook documents found in %s", runbook_path)
        return 0

    # Upload to search index
    from azure.search.documents import SearchClient

    endpoint_search = get_env("AZURE_SEARCH_ENDPOINT")
    client = SearchClient(
        endpoint=endpoint_search,
        index_name=index_name,
        credential=_get_search_credential(),
    )
    result = client.upload_documents(documents)
    succeeded = sum(1 for r in result if r.succeeded)
    logger.info("Indexed %d/%d runbook chunks", succeeded, len(documents))
    return succeeded


def search_runbooks_rag(query: str, top_k: int = 3) -> list[dict]:
    """Perform semantic search on the runbooks index.

    Returns a list of dicts with 'content', 'title', 'source_file', 'score'.
    """
    try:
        client = _get_search_client()
        search_config = get_tool_config("search")

        results = client.search(
            search_text=query,
            query_type="semantic",
            semantic_configuration_name=search_config.get(
                "semantic_config", "runbooks-semantic"
            ),
            top=top_k,
            select=["content", "title", "source_file"],
        )

        docs = []
        for result in results:
            docs.append({
                "content": result["content"],
                "title": result["title"],
                "source_file": result["source_file"],
                "score": result.get("@search.reranker_score", 0),
            })
        return docs

    except Exception as e:
        logger.error("Runbook search failed: %s", e)
        return []
