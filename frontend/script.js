
"use strict";

// Application state
let currentTicketId = null;
let currentRecommendation = "";
let analysisInProgress = false;
let reviewInProgress = false;


// DOM elements
const ticketForm = document.getElementById("ticket-form");
const reviewForm = document.getElementById("review-form");

const ticketTitle = document.getElementById("ticket-title");
const ticketDescription = document.getElementById("ticket-description");
const ticketPriority = document.getElementById("ticket-priority");

const analyzeButton = document.getElementById("analyze-button");
const loadingMessage = document.getElementById("loading-message");
const errorMessage = document.getElementById("error-message");

const systemStatus = document.getElementById("system-status");

const resultSection = document.getElementById("result-section");
const resultTicketId = document.getElementById("result-ticket-id");
const recommendationOutput = document.getElementById("recommendation-output");
const knowledgeSources = document.getElementById("knowledge-sources");
const reviewStatus = document.getElementById("review-status");

const reviewSection = document.getElementById("review-section");
const reviewerComment = document.getElementById("reviewer-comment");
const editedRecommendation = document.getElementById("edited-recommendation");
const editSection = document.getElementById("edit-section");

const approveButton = document.getElementById("approve-button");
const rejectButton = document.getElementById("reject-button");
const editButton = document.getElementById("edit-button");
const saveEditButton = document.getElementById("save-edit-button");

const reviewMessage = document.getElementById("review-message");
const reviewHistory = document.getElementById("review-history");
const refreshHistoryButton = document.getElementById("refresh-history-button");


// API request helper
async function apiRequest(url, options = {}) {
    const response = await fetch(url, options);

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error("The server returned an unexpected response.");
    }

    if (!response.ok) {

        if (Array.isArray(data.detail)) {
            const validationErrors = data.detail
                .map(error => error.msg)
                .join("; ");

            throw new Error(validationErrors);
        }

        throw new Error(
            typeof data.detail === "string"
                ? data.detail
                : "The request could not be completed."
        );
    }

    return data;
}


// Safely format inline bold and italic text
function appendFormattedText(container, text) {

    const pattern = /(\*\*[^*\n]+\*\*|__[^_\n]+__|\*[^*\n]+\*|_[^_\n]+_)/g;

    let lastIndex = 0;

    for (const match of text.matchAll(pattern)) {

        if (match.index > lastIndex) {
            container.appendChild(
                document.createTextNode(
                    text.slice(lastIndex, match.index)
                )
            );
        }

        const value = match[0];

        const isBold =
            value.startsWith("**") ||
            value.startsWith("__");

        const element = document.createElement(
            isBold ? "strong" : "em"
        );

        element.textContent = isBold
            ? value.slice(2, -2)
            : value.slice(1, -1);

        container.appendChild(element);

        lastIndex = match.index + value.length;
    }

    if (lastIndex < text.length) {
        container.appendChild(
            document.createTextNode(
                text.slice(lastIndex)
            )
        );
    }
}


// Safely render recommendation formatting
function renderRecommendation(container, recommendation) {

    container.replaceChildren();
    container.classList.add("formatted-recommendation");

    if (typeof recommendation !== "string" ||
        !recommendation.trim()) {

        const message = document.createElement("p");
        message.textContent = "No recommendation available.";

        container.appendChild(message);
        return;
    }

    const lines = recommendation
        .replace(/\r\n?/g, "\n")
        .split("\n");

    let currentList = null;
    let currentListType = null;

    function resetList() {
        currentList = null;
        currentListType = null;
    }

    for (const rawLine of lines) {

        const line = rawLine.trim();

        if (!line) {
            resetList();
            continue;
        }

        // Markdown headings
        const headingMatch = line.match(
            /^#{1,6}\s+(.+)$/
        );

        if (headingMatch) {

            resetList();

            const heading = document.createElement("h4");
            heading.className = "recommendation-heading";

            appendFormattedText(
                heading,
                headingMatch[1]
            );

            container.appendChild(heading);
            continue;
        }

        // Fully bold section headings
        const boldHeadingMatch = line.match(
            /^\*\*(.+)\*\*$/
        );

        if (boldHeadingMatch) {

            resetList();

            const heading = document.createElement("h4");
            heading.className = "recommendation-heading";

            appendFormattedText(
                heading,
                boldHeadingMatch[1]
            );

            container.appendChild(heading);
            continue;
        }

        // Unordered and ordered lists
        const bulletMatch = line.match(
            /^[-*+]\s+(.+)$/
        );

        const numberedMatch = line.match(
            /^(\d+)[.)]\s+(.+)$/
        );

        if (bulletMatch || numberedMatch) {

            const listType = bulletMatch ? "ul" : "ol";

            if (!currentList ||
                currentListType !== listType) {

                currentList = document.createElement(
                    listType
                );

                currentList.className =
                    "recommendation-list";

                currentListType = listType;

                if (numberedMatch) {

                    const startNumber = Number(
                        numberedMatch[1]
                    );

                    if (Number.isSafeInteger(startNumber) &&
                        startNumber > 0 &&
                        startNumber <= 2147483647) {

                        currentList.start = startNumber;
                    }
                }

                container.appendChild(currentList);
            }

            const listItem = document.createElement("li");

            const content = bulletMatch
                ? bulletMatch[1]
                : numberedMatch[2];

            appendFormattedText(listItem, content);

            currentList.appendChild(listItem);
            continue;
        }

        // Horizontal separators
        if (/^(-{3,}|\*{3,}|_{3,})$/.test(line)) {

            resetList();

            const separator = document.createElement("hr");

            separator.className =
                "recommendation-separator";

            container.appendChild(separator);
            continue;
        }

        // Standard paragraphs
        resetList();

        const paragraph = document.createElement("p");

        paragraph.className = "recommendation-paragraph";

        appendFormattedText(paragraph, line);

        container.appendChild(paragraph);
    }
}


// Check backend health
async function checkSystemHealth() {
    try {
        const data = await apiRequest("/health");

        if (data.status === "healthy") {
            systemStatus.textContent = "System Online";
            systemStatus.className = "system-status online";
        } else {
            throw new Error("Unexpected system status.");
        }

    } catch {
        systemStatus.textContent = "System Offline";
        systemStatus.className = "system-status offline";
    }
}


// Display analysis errors
function showError(message) {
    errorMessage.textContent = message;
    errorMessage.hidden = false;
}


// Display review messages
function showReviewMessage(message, isError = false) {
    reviewMessage.textContent = message;

    reviewMessage.className = isError
        ? "review-message error"
        : "review-message";

    reviewMessage.hidden = false;
}


// Format review status
function formatStatus(status) {
    const labels = {
        pending: "Pending Review",
        pending_review: "Pending Review",
        approved: "Approved",
        rejected: "Rejected",
        edited: "Edited"
    };

    return labels[status] || "Unknown";
}


// Create a status badge
function createStatusBadge(status) {
    const badge = document.createElement("span");

    badge.classList.add("status-badge");

    const allowedStatuses = [
        "pending",
        "pending_review",
        "approved",
        "rejected",
        "edited"
    ];

    if (allowedStatuses.includes(status)) {
        badge.classList.add(status);
    }

    badge.textContent = formatStatus(status);

    return badge;
}


// Update current review status
function updateReviewStatus(status) {
    const badge = createStatusBadge(status);

    reviewStatus.className = badge.className;
    reviewStatus.textContent = badge.textContent;
}


// Enable or disable review controls
function setReviewControls(disabled) {
    approveButton.disabled = disabled;
    rejectButton.disabled = disabled;
    editButton.disabled = disabled;
    saveEditButton.disabled = disabled;
    reviewerComment.disabled = disabled;
    editedRecommendation.disabled = disabled;
}


// Reset review interface
function resetReviewInterface() {
    reviewerComment.value = "";
    editedRecommendation.value = "";

    editSection.hidden = true;
    saveEditButton.hidden = true;
    reviewMessage.hidden = true;

    editButton.textContent = "Edit Recommendation";

    setReviewControls(false);
}


// Display retrieved knowledge documents
function displayKnowledgeSources(documents) {
    knowledgeSources.replaceChildren();

    if (!Array.isArray(documents) || documents.length === 0) {
        const message = document.createElement("p");

        message.className = "empty-state";
        message.textContent =
            "No relevant knowledge-base documents were retrieved.";

        knowledgeSources.appendChild(message);
        return;
    }

    documents.forEach(documentItem => {
        const sourceItem = document.createElement("div");
        sourceItem.className = "source-item";

        const sourceName = document.createElement("p");
        sourceName.className = "source-name";
        sourceName.textContent = documentItem.source;

        const sourceContent = document.createElement("p");
        sourceContent.className = "source-content";
        sourceContent.textContent = documentItem.content;

        sourceItem.append(sourceName, sourceContent);
        knowledgeSources.appendChild(sourceItem);
    });
}


// Analyze a support ticket
ticketForm.addEventListener("submit", async event => {
    event.preventDefault();

    if (analysisInProgress || reviewInProgress) {
        return;
    }

    errorMessage.hidden = true;

    const title = ticketTitle.value.trim();
    const description = ticketDescription.value.trim();

    if (title.length < 3) {
        showError("Ticket title must contain at least 3 characters.");
        return;
    }

    if (description.length < 10) {
        showError("Issue description must contain at least 10 characters.");
        return;
    }

    const ticket = {
        title: title,
        description: description,
        priority: ticketPriority.value
    };

    analysisInProgress = true;

    analyzeButton.disabled = true;
    analyzeButton.textContent = "Analyzing...";
    loadingMessage.hidden = false;

    resultSection.hidden = true;
    reviewSection.hidden = true;

    currentTicketId = null;
    currentRecommendation = "";

    try {
        const data = await apiRequest("/tickets/analyze", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify(ticket)
        });

        currentTicketId = data.ticket_id;
        currentRecommendation = data.recommendation;

        resultTicketId.textContent = currentTicketId;

        renderRecommendation(
            recommendationOutput,
            currentRecommendation
        );

        updateReviewStatus(data.status);
        displayKnowledgeSources(data.retrieved_documents);

        resetReviewInterface();

        resultSection.hidden = false;
        reviewSection.hidden = false;

        resultSection.scrollIntoView({
            behavior: "smooth",
            block: "start"
        });

        await loadReviewHistory();

    } catch (error) {
        showError(error.message);

    } finally {
        analysisInProgress = false;

        analyzeButton.disabled = false;
        analyzeButton.textContent = "Analyze Ticket";
        loadingMessage.hidden = true;
    }
});


// Submit a human review
async function submitReview(status) {

    if (!currentTicketId || reviewInProgress || analysisInProgress) {
        return;
    }

    reviewMessage.hidden = true;

    const comment = reviewerComment.value.trim();

    const review = {
        status: status,
        reviewer_comment: comment || null
    };

    if (status === "edited") {
        const editedText = editedRecommendation.value.trim();

        if (editedText.length < 10) {
            showReviewMessage(
                "Edited recommendation must contain at least 10 characters.",
                true
            );

            return;
        }

        if (editedText.length > 5000) {
            showReviewMessage(
                "Edited recommendation cannot exceed 5000 characters.",
                true
            );

            return;
        }

        review.edited_recommendation = editedText;
    }

    reviewInProgress = true;

    setReviewControls(true);
    analyzeButton.disabled = true;

    try {
        const data = await apiRequest(
            `/reviews/${encodeURIComponent(currentTicketId)}`,
            {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify(review)
            }
        );

        updateReviewStatus(data.status);

        if (status === "edited") {

            currentRecommendation =
                review.edited_recommendation;

            renderRecommendation(
                recommendationOutput,
                currentRecommendation
            );
        }

        editSection.hidden = true;
        saveEditButton.hidden = true;

        editButton.textContent = "Edit Recommendation";

        showReviewMessage(data.message);

        await loadReviewHistory();

    } catch (error) {
        showReviewMessage(error.message, true);

    } finally {
        reviewInProgress = false;

        setReviewControls(false);
        analyzeButton.disabled = false;
    }
}


// Review button events
approveButton.addEventListener("click", () => {
    submitReview("approved");
});

rejectButton.addEventListener("click", () => {
    submitReview("rejected");
});

editButton.addEventListener("click", () => {

    if (editSection.hidden) {
        editedRecommendation.value = currentRecommendation;

        editSection.hidden = false;
        saveEditButton.hidden = false;

        editButton.textContent = "Cancel Edit";

        editedRecommendation.focus();

    } else {
        editSection.hidden = true;
        saveEditButton.hidden = true;

        editButton.textContent = "Edit Recommendation";
    }
});

saveEditButton.addEventListener("click", () => {
    submitReview("edited");
});

reviewForm.addEventListener("submit", event => {
    event.preventDefault();
});


// Format database timestamps
function formatTimestamp(timestamp) {
    if (!timestamp) {
        return "Date unavailable";
    }

    const utcTimestamp = timestamp.replace(" ", "T") + "Z";
    const date = new Date(utcTimestamp);

    if (Number.isNaN(date.getTime())) {
        return timestamp;
    }

    return date.toLocaleString();
}


// Display review history
function displayReviewHistory(reviews) {
    reviewHistory.replaceChildren();

    if (!Array.isArray(reviews) || reviews.length === 0) {
        const message = document.createElement("p");

        message.className = "empty-state";
        message.textContent = "No ticket reviews are available yet.";

        reviewHistory.appendChild(message);
        return;
    }

    reviews.forEach(review => {
        const historyItem = document.createElement("div");
        historyItem.className = "history-item";

        const historyHeader = document.createElement("div");
        historyHeader.className = "history-header";

        const ticketId = document.createElement("span");
        ticketId.className = "history-ticket-id";
        ticketId.textContent = `Ticket ID: ${review.ticket_id}`;

        const statusBadge = createStatusBadge(review.status);

        historyHeader.append(ticketId, statusBadge);

        const recommendation = document.createElement("div");
        recommendation.className = "history-recommendation";

        renderRecommendation(
            recommendation,
            review.recommendation
        );

        const comment = document.createElement("p");
        comment.className = "history-comment";
        comment.textContent = review.reviewer_comment
            ? `Reviewer comment: ${review.reviewer_comment}`
            : "No reviewer comments.";

        const updatedAt = document.createElement("p");
        updatedAt.className = "history-date";
        updatedAt.textContent =
            `Updated: ${formatTimestamp(review.updated_at)}`;

        historyItem.append(
            historyHeader,
            recommendation,
            comment,
            updatedAt
        );

        reviewHistory.appendChild(historyItem);
    });
}


// Retrieve review history from FastAPI
async function loadReviewHistory() {
    refreshHistoryButton.disabled = true;

    try {
        const data = await apiRequest("/reviews");

        displayReviewHistory(data.reviews);

    } catch (error) {
        reviewHistory.textContent =
            `Unable to load review history: ${error.message}`;

    } finally {
        refreshHistoryButton.disabled = false;
    }
}


// Refresh history manually
refreshHistoryButton.addEventListener("click", loadReviewHistory);


// Initialize application
checkSystemHealth();
loadReviewHistory();
