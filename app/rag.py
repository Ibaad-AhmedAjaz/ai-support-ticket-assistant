
import re
from pathlib import Path

import chromadb
from sentence_transformers import SentenceTransformer


# Project folders
BASE_DIR = Path(__file__).resolve().parent.parent
KNOWLEDGE_BASE_DIR = BASE_DIR / "knowledge_base"
CHROMA_DIR = BASE_DIR / "data" / "chroma_db"


# Load the embedding model
embedding_model = SentenceTransformer("all-MiniLM-L6-v2")


# Initialize database resources
client = None
collection = None


def initialize_vector_database(testing: bool = False):
    """Initialize the appropriate vector database."""

    global client, collection

    if testing:
        client = chromadb.EphemeralClient()

    else:
        CHROMA_DIR.mkdir(parents=True, exist_ok=True)

        client = chromadb.PersistentClient(
            path=str(CHROMA_DIR)
        )

    collection = client.get_or_create_collection(
        name="support_knowledge"
    )


def is_document_heading(text: str):
    """Identify standalone document headings."""

    return (
        text.upper().startswith("DOCUMENT:")
        and len(text.splitlines()) == 1
    )


def is_safety_section(text: str):
    """Identify documented safety and approval sections."""

    heading = text.splitlines()[0].strip().lower()

    safety_keywords = [
        "important",
        "authorization",
        "approval",
        "safety",
        "precaution",
        "restriction",
        "warning"
    ]

    return any(
        keyword in heading
        for keyword in safety_keywords
    )


def load_knowledge_base():
    """Load troubleshooting documents into ChromaDB."""

    if collection is None:
        initialize_vector_database()

    documents = []

    for file_path in sorted(
        KNOWLEDGE_BASE_DIR.glob("*.txt")
    ):

        content = file_path.read_text(
            encoding="utf-8"
        )

        chunks = [
            chunk.strip()
            for chunk in content.split("\n\n")
            if chunk.strip()
        ]

        category = file_path.stem.replace(
            "_troubleshooting", ""
        )

        for index, chunk in enumerate(chunks):

            # Skip standalone document titles
            if is_document_heading(chunk):
                continue

            documents.append({
                "id": f"{file_path.stem}_{index}",
                "text": chunk,
                "source": file_path.name,
                "category": category,
                "is_safety": is_safety_section(chunk)
            })

    if not documents:
        raise RuntimeError(
            "No knowledge-base documents found."
        )

    # Remove existing documents before reloading
    existing = collection.get()

    if existing["ids"]:
        collection.delete(ids=existing["ids"])

    texts = [
        doc["text"]
        for doc in documents
    ]

    embeddings = embedding_model.encode(
        texts
    ).tolist()

    collection.add(
        ids=[
            doc["id"]
            for doc in documents
        ],
        documents=texts,
        embeddings=embeddings,
        metadatas=[
            {
                "source": doc["source"],
                "category": doc["category"],
                "is_safety": doc["is_safety"]
            }
            for doc in documents
        ]
    )


def contains_keyword(text: str, keyword: str):
    """Match complete words or phrases."""

    pattern = (
        r"\b"
        + re.escape(keyword)
        + r"\b"
    )

    return re.search(
        pattern,
        text,
        flags=re.IGNORECASE
    ) is not None


def detect_category(question: str):
    """Identify the support issue category."""

    categories = {
        "onboarding": [
            "onboarding",
            "new hire",
            "new hires",
            "new employee",
            "new employees",
            "onboarding task",
            "onboarding tasks",
            "task assignment",
            "task generation",
            "eligibility criteria"
        ],

        "api": [
            "api",
            "apis",
            "endpoint",
            "endpoints",
            "http status",
            "http error",
            "request payload",
            "json response",
            "401",
            "403",
            "404",
            "500"
        ],

        "payroll": [
            "payroll",
            "deduction",
            "deductions",
            "benefit",
            "benefits",
            "enrollment",
            "pay profile",
            "pay period",
            "salary",
            "earnings",
            "compensation",
            "payslip",
            "payslips",
            "paycheck",
            "paychecks"
        ]
    }

    for category, keywords in categories.items():

        if any(
            contains_keyword(question, keyword)
            for keyword in keywords
        ):
            return category

    return "unknown"


def search_knowledge_base(
    question: str,
    top_k: int = 5
):
    """Retrieve relevant knowledge and safety requirements."""

    if collection is None:
        raise RuntimeError(
            "Vector database has not been initialized."
        )

    if top_k < 1:
        raise ValueError(
            "top_k must be at least 1."
        )

    total_documents = collection.count()

    if total_documents == 0:
        return []

    category = detect_category(question)

    # Do not retrieve unrelated documents
    if category == "unknown":
        return []

    matching_documents = collection.get(
        where={"category": category}
    )

    if not matching_documents["ids"]:
        return []

    question_embedding = embedding_model.encode(
        [question]
    ).tolist()

    results = collection.query(
        query_embeddings=question_embedding,
        n_results=min(
            top_k,
            len(matching_documents["ids"])
        ),
        where={"category": category}
    )

    matches = []
    retrieved_ids = set()

    # Add semantically relevant documents
    for document_id, text, metadata in zip(
        results["ids"][0],
        results["documents"][0],
        results["metadatas"][0]
    ):

        matches.append({
            "content": text,
            "source": metadata["source"]
        })

        retrieved_ids.add(document_id)

    # Always include recognized safety sections
    # from the selected category
    safety_documents = collection.get(
        where={
            "$and": [
                {"category": category},
                {"is_safety": True}
            ]
        }
    )

    for document_id, text, metadata in zip(
        safety_documents["ids"],
        safety_documents["documents"],
        safety_documents["metadatas"]
    ):

        if document_id not in retrieved_ids:

            matches.append({
                "content": text,
                "source": metadata["source"]
            })

            retrieved_ids.add(document_id)

    return matches
