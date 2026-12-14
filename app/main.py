
import logging
from contextlib import asynccontextmanager
from enum import Enum
from pathlib import Path
from uuid import uuid4

from fastapi import FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field, field_validator

from app.rag import load_knowledge_base, search_knowledge_base
from app.llm import generate_answer
from app.review import (
    initialize_database,
    save_recommendation,
    update_review,
    get_reviews
)
from app.security import (
    protect_ticket_analysis,
    protect_review,
    protect_review_history
)
from app.middleware import SecurityMiddleware
from app.session import get_or_create_session


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


# Frontend directory
BASE_DIR = Path(__file__).resolve().parent.parent
FRONTEND_DIR = BASE_DIR / "frontend"


class TicketPriority(str, Enum):
    LOW = "Low"
    MEDIUM = "Medium"
    HIGH = "High"
    CRITICAL = "Critical"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Initialize application resources during startup."""

    initialize_database()
    load_knowledge_base()

    yield


app = FastAPI(
    title="AI-Powered Support Ticket Assistant",
    description="AI support recommendations with knowledge retrieval and human review.",
    lifespan=lifespan
)


# Register security middleware
app.add_middleware(SecurityMiddleware)


# Serve frontend static files
app.mount(
    "/static",
    StaticFiles(directory=str(FRONTEND_DIR)),
    name="static"
)


def get_client_ip(request: Request):
    """Identify the client using the ASGI request information."""

    if request.client is None:
        return "unknown"

    return request.client.host


class TicketRequest(BaseModel):
    title: str = Field(min_length=3, max_length=150)
    description: str = Field(min_length=10, max_length=5000)
    priority: TicketPriority = TicketPriority.MEDIUM

    @field_validator("title", "description", mode="before")
    @classmethod
    def reject_blank_text(cls, value):

        if isinstance(value, str):

            if not value.strip():
                raise ValueError(
                    "This field cannot contain only spaces."
                )

            return value.strip()

        return value


class ReviewRequest(BaseModel):
    status: str

    reviewer_comment: str | None = Field(
        default=None,
        max_length=1000
    )

    edited_recommendation: str | None = Field(
        default=None,
        min_length=10,
        max_length=5000
    )

    @field_validator(
        "reviewer_comment",
        "edited_recommendation",
        mode="before"
    )
    @classmethod
    def reject_blank_review_text(cls, value):

        if isinstance(value, str):

            if not value.strip():
                raise ValueError(
                    "This field cannot contain only spaces."
                )

            return value.strip()

        return value


@app.get("/", include_in_schema=False)
def home(request: Request):
    """Serve the frontend and initialize the visitor session."""

    response = FileResponse(
        FRONTEND_DIR / "index.html"
    )

    get_or_create_session(
        request,
        response
    )

    return response


@app.get("/api")
def api_home():
    return {
        "message": "AI Support Ticket Assistant is running!"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.post("/tickets/analyze")
def analyze_ticket(
    ticket: TicketRequest,
    request: Request,
    response: Response
):

    # Enforce individual and global analysis limits
    client_ip = get_client_ip(request)

    protect_ticket_analysis(client_ip)

    # Identify the visitor session
    session_id = get_or_create_session(
        request,
        response
    )

    ticket_id = str(uuid4())

    ticket_text = (
        f"Title: {ticket.title}\n"
        f"Description: {ticket.description}\n"
        f"Priority: {ticket.priority.value}"
    )

    try:
        matches = search_knowledge_base(ticket_text)

        if not matches:
            logger.info(
                "No knowledge-base matches for ticket ID: %s",
                ticket_id
            )

            recommendation = (
                "The available knowledge base does not contain "
                "enough information to determine the exact cause. "
                "This ticket requires manual investigation by "
                "a technical support analyst. No automated "
                "resolution has been generated."
            )

        else:
            context = "\n\n".join(
                f"Source: {item['source']}\n{item['content']}"
                for item in matches
            )

            recommendation = generate_answer(
                ticket_text,
                context
            )

        # Save the recommendation with session ownership
        save_recommendation(
            ticket_id=ticket_id,
            recommendation=recommendation,
            session_id=session_id
        )

        return {
            "ticket_id": ticket_id,
            "status": "pending_review",
            "recommendation": recommendation,
            "retrieved_documents": matches
        }

    except Exception:
        logger.exception(
            "Ticket analysis failed for ticket ID: %s",
            ticket_id
        )

        raise HTTPException(
            status_code=500,
            detail=(
                "Unable to analyze the ticket at this time. "
                "Please try again later."
            )
        )


@app.post("/reviews/{ticket_id}")
def review_ticket(
    ticket_id: str,
    review: ReviewRequest,
    request: Request,
    response: Response
):

    # Enforce human review request limits
    client_ip = get_client_ip(request)

    protect_review(client_ip)

    # Identify the visitor session
    session_id = get_or_create_session(
        request,
        response
    )

    if review.status not in [
        "approved",
        "rejected",
        "edited"
    ]:

        raise HTTPException(
            status_code=400,
            detail="Status must be approved, rejected, or edited."
        )

    recommendation = None

    if review.status == "edited":

        if not review.edited_recommendation:

            raise HTTPException(
                status_code=400,
                detail="Please provide the edited recommendation."
            )

        recommendation = review.edited_recommendation

    # Update only reviews owned by the current session
    success = update_review(
        ticket_id=ticket_id,
        status=review.status,
        session_id=session_id,
        reviewer_comment=review.reviewer_comment,
        recommendation=recommendation
    )

    if not success:

        raise HTTPException(
            status_code=404,
            detail="Ticket review not found."
        )

    return {
        "ticket_id": ticket_id,
        "status": review.status,
        "message": "Review saved successfully."
    }


@app.get("/reviews")
def list_reviews(
    request: Request,
    response: Response
):

    # Enforce review history request limits
    client_ip = get_client_ip(request)

    protect_review_history(client_ip)

    # Identify the visitor session
    session_id = get_or_create_session(
        request,
        response
    )

    # Return only reviews owned by the current session
    return {
        "reviews": get_reviews(session_id)
    }
