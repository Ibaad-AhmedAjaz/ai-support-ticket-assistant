
# AI-Powered Support Ticket Assistant

An AI-powered technical support application that uses Retrieval-Augmented Generation (RAG) to analyze support tickets, retrieve relevant troubleshooting documentation, and generate structured resolution recommendations with human-in-the-loop review.

## Project Overview

Technical support teams often spend considerable time investigating incidents, searching documentation, and preparing resolution recommendations.

This application demonstrates how artificial intelligence can assist technical support analysts by retrieving relevant knowledge and generating contextual troubleshooting recommendations while keeping human reviewers in control of the final decision.

## Key Features

- AI-powered support ticket analysis using Google Gemini.
- Retrieval-Augmented Generation (RAG).
- Semantic search using Sentence Transformers.
- Category-based knowledge retrieval using ChromaDB.
- Structured troubleshooting recommendations.
- Retrieval of relevant authorization and safety requirements.
- Human-in-the-loop approval, rejection, and editing.
- Persistent review history using SQLite.
- Anonymous session-based review isolation.
- API rate limiting and request size protection.
- Input validation and secure error handling.
- Responsive web interface.
- 39 passing automated tests.

## Supported Ticket Categories

| Category | Example Issues |
|---|---|
| Payroll | Missing deductions, incorrect salary calculations, payroll discrepancies |
| Employee Onboarding | Missing onboarding tasks, workflow and assignment issues |
| API Integration | Authentication errors, failed requests, integration issues |

Tickets outside the supported knowledge base are flagged for manual investigation rather than receiving unsupported AI-generated resolutions.

## Technology Stack

| Component | Technology |
|---|---|
| Programming Language | Python |
| Backend Framework | FastAPI |
| Application Server | Uvicorn |
| Large Language Model | Google Gemini |
| Embedding Model | all-MiniLM-L6-v2 |
| Embedding Framework | Sentence Transformers |
| Vector Database | ChromaDB |
| Relational Database | SQLite |
| Frontend | HTML, CSS, JavaScript |
| Data Validation | Pydantic |
| Automated Testing | Pytest, FastAPI TestClient |
| Environment Management | python-dotenv |

## System Architecture

```mermaid
flowchart TD
    A[User / Support Analyst] --> B[Web Interface]
    B --> C[FastAPI Backend]
    C --> D[Security and Input Validation]
    D --> E[Ticket Analysis]
    E --> F[Category Identification]
    F --> G[Sentence Transformers]
    G --> H[ChromaDB Vector Search]
    I[Synthetic Knowledge Base] --> H
    H --> J[Retrieved Knowledge]
    J --> K[Google Gemini LLM]
    K --> L[Structured Recommendation]
    L --> M[SQLite Database]
    L --> N[Human Review]
    N --> O[Approve / Reject / Edit]
    O --> M
    M --> P[Session-Based Review History]
    P --> B
```

## Application Workflow

1. The user submits a support ticket containing a title, description, and priority.
2. FastAPI validates the request and applies rate limits.
3. The retrieval system identifies the relevant support category.
4. Sentence Transformers generates a semantic embedding of the ticket.
5. ChromaDB retrieves relevant troubleshooting documentation.
6. Relevant safety and authorization requirements are included in the retrieved context.
7. Google Gemini generates a structured troubleshooting recommendation.
8. The recommendation is saved in SQLite with a pending review status.
9. A human reviewer approves, rejects, or edits the recommendation.
10. The final review is stored and displayed in the visitor's session-specific review history.

## AI Recommendation Structure

Generated recommendations are organized into six sections:

1. Issue Summary
2. Confirmed Findings
3. Possible Causes
4. Troubleshooting Steps
5. Recommended Resolution
6. Information Gaps

The application instructs the language model to distinguish confirmed findings from possible causes, avoid unsupported conclusions, and respect documented authorization requirements.

## Human-in-the-Loop Review

AI-generated recommendations are not automatically executed.

Reviewers can:

- Approve a recommendation.
- Reject an incorrect or unsuitable recommendation.
- Edit a recommendation before accepting it.
- Add reviewer comments.
- View previous recommendations and review decisions.

This approach demonstrates responsible AI-assisted technical support workflows.

## Project Structure

```text
ai-support-ticket-assistant/
├── app/
│   ├── __init__.py
│   ├── main.py
│   ├── rag.py
│   ├── llm.py
│   ├── review.py
│   ├── security.py
│   ├── middleware.py
│   └── session.py
├── frontend/
│   ├── index.html
│   ├── style.css
│   └── script.js
├── knowledge_base/
│   ├── payroll_troubleshooting.txt
│   ├── onboarding_troubleshooting.txt
│   └── api_troubleshooting.txt
├── data/
├── tests/
│   └── test_api.py
├── .env.example
├── .gitignore
├── .python-version
├── requirements.txt
├── requirements-dev.txt
└── README.md
```

The data directory contains locally generated databases and is created or populated during application initialization.

## Local Installation

### Prerequisites

- Python 3.14.4 (locally tested version)
- Git
- Google Gemini API key
- Internet access for initial embedding model download and Gemini API requests

### 1. Clone the repository

```bash
git clone https://github.com/Ibaad-AhmedAjaz/ai-support-ticket-assistant.git
cd ai-support-ticket-assistant
```

### 2. Create a virtual environment

```bash
python -m venv venv
```

### 3. Activate the virtual environment

Windows Command Prompt:

```cmd
venv\Scripts\activate.bat
```

Linux or macOS:

```bash
source venv/bin/activate
```

### 4. Install dependencies

```bash
python -m pip install -r requirements.txt
```

### 5. Configure environment variables

Create a `.env` file using `.env.example` as a reference.

```env
GEMINI_API_KEY=your_gemini_api_key_here
ANALYSIS_RATE_LIMIT=5
DAILY_ANALYSIS_LIMIT=100
REVIEW_RATE_LIMIT=20
HISTORY_RATE_LIMIT=30
MAX_REQUEST_SIZE=65536
SESSION_COOKIE_SECURE=false
```

Replace the placeholder with your own Gemini API key.

Never commit your actual `.env` file or API credentials to version control.

### 6. Start the application

```bash
python -m uvicorn app.main:app --reload
```

### 7. Access the application

Web interface:

http://127.0.0.1:8000

Interactive API documentation:

http://127.0.0.1:8000/docs

Health check:

http://127.0.0.1:8000/health

The initial startup may take longer while the embedding model is downloaded and the knowledge base is initialized.

## API Endpoints

| Method | Endpoint | Description |
|---|---|---|
| GET | `/` | Web application interface |
| GET | `/api` | API welcome response |
| GET | `/health` | Application health check |
| POST | `/tickets/analyze` | Analyze a support ticket |
| POST | `/reviews/{ticket_id}` | Approve, reject, or edit a recommendation |
| GET | `/reviews` | Retrieve session-specific review history |
| GET | `/docs` | Interactive Swagger API documentation |

## Example API Request

POST `/tickets/analyze`

```json
{
  "title": "API request returning 401",
  "description": "An integration request is returning an HTTP 401 Unauthorized error.",
  "priority": "High"
}
```

The response contains a unique ticket identifier, review status, AI-generated recommendation, and retrieved knowledge documents.

## Security and API Protection

The application implements baseline security controls suitable for a portfolio demonstration:

- Per-IP ticket analysis rate limiting.
- Global ticket analysis request limits.
- Review and history endpoint rate limiting.
- Maximum request body size enforcement.
- Pydantic-based input validation.
- Cryptographically generated anonymous session identifiers.
- HttpOnly session cookies.
- SameSite=Lax cookie configuration.
- Configurable HTTPS-only session cookies.
- Session-based review ownership enforcement.
- HTTP security response headers.
- Generic client-facing error messages.
- Environment-based API credential management.

### Default Rate Limits

| Operation | Limit |
|---|---|
| Ticket analysis | 5 requests per IP per minute |
| Global ticket analysis | 100 requests per rolling 24 hours per process |
| Review submission | 20 requests per IP per minute |
| Review history | 30 requests per IP per minute |
| Request body size | 64 KiB |

These limits are configurable through environment variables.

## Automated Testing

Install the development dependencies:

```bash
python -m pip install -r requirements-dev.txt
```

Execute the test suite:

```bash
python -m pytest -v
```

### Latest Local Test Results

| Test Category | Passed |
|---|---:|
| Original application functionality | 22 |
| Rate limiting | 4 |
| Request size protection | 2 |
| Security headers | 2 |
| Session cookie management | 4 |
| Session isolation and review ownership | 3 |
| Additional input validation | 2 |
| Total | 39 |

Latest result:

```text
39 passed, 1 warning in 10.67s
```

The warning originates from a ChromaDB dependency using a deprecated Python function.

Automated tests use temporary SQLite databases, an ephemeral vector database, mocked Gemini responses, and isolated rate limiter state.

## Data Privacy

This project uses synthetic troubleshooting documentation created for demonstration purposes.

It does not include confidential employer documentation, real employee records, customer information, or proprietary production data.

Users should not submit passwords, API keys, personal employee information, or other sensitive information because ticket content may be transmitted to an external AI service.

## Current Limitations

- Knowledge retrieval is limited to the available synthetic documentation.
- AI-generated recommendations may contain inaccuracies and require human verification.
- Prompt instructions reduce but do not eliminate prompt injection risks.
- Anonymous sessions are not a substitute for authenticated user accounts.
- Session access depends on possession of the session cookie.
- In-memory rate limits reset when the application restarts.
- Rate limits are maintained independently by each application process.
- Analysis request limits do not guarantee a maximum Gemini API cost.
- SQLite persistence depends on the hosting environment.
- Sentence Transformers and PyTorch require sufficient memory and computing resources.
- Cloud deployment and Linux compatibility require separate verification.
- The application is a portfolio demonstration, not a production-certified enterprise support system.

## Potential Future Enhancements

- User authentication and role-based access control.
- Redis-backed distributed rate limiting.
- PostgreSQL database integration.
- Expanded knowledge base coverage.
- Integration with ITSM platforms.
- Automated retrieval and recommendation quality evaluation.
- Support ticket analytics and reporting.
- Containerized deployment using Docker.
- Continuous integration and automated deployment.

## Project Purpose

This project was developed as a hands-on portfolio application combining technical support workflows, Python backend development, artificial intelligence, semantic search, API development, database management, automated testing, and application security.

It demonstrates how AI can assist support analysts while maintaining human oversight and responsible troubleshooting practices.

## Author

**Ibaad Ahmed Ajaz**

B.E. Computer Science and Engineering (Artificial Intelligence and Machine Learning)

GitHub: https://github.com/Ibaad-AhmedAjaz

LinkedIn: https://www.linkedin.com/in/ibaadahmed5772/
