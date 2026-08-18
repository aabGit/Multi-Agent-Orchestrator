"""Starter prompts for the React sidebar.

The UI must call GET /prompts — it does not hardcode these strings.
Most chips fill the composer; Send is a separate click.
The Summarize chip (id=summarize) is the only summarize control. If the
composer has text, the UI calls POST /summarize; if empty, it fills this
instruction. There is no second “Summarize input” button.
"""

from __future__ import annotations


def list_prompts() -> list[dict]:
    """Return example questions. size is only for sidebar grouping."""
    return [
        {
            "id": "summarize",
            "size": "small",
            "title": "Summarize",
            "text": "Summarize the following in 5-8 bullets:\n\n",
        },
        {
            "id": "rag",
            "size": "small",
            "title": "What is RAG?",
            "text": "What is RAG? Explain retrieval, embeddings, and generation in short bullets.",
        },
        {
            "id": "react",
            "size": "small",
            "title": "What is React?",
            "text": "What is React, and how is this chat UI built with it?",
        },
        {
            "id": "hooks",
            "size": "small",
            "title": "What are custom hooks in React?",
            "text": "What are custom hooks in React? Give useState, useEffect, and one custom hook example like useDisclosure.",
        },
        {
            "id": "nodejs",
            "size": "small",
            "title": "What is Node.js?",
            "text": "What is Node.js, and how is it different from the browser JavaScript runtime?",
        },
        {
            "id": "angular",
            "size": "small",
            "title": "What is Angular?",
            "text": "What is Angular, and how is it different from React?",
        },
        {
            "id": "microservice",
            "size": "small",
            "title": "What is a microservice?",
            "text": "What is a microservice? Name the Python services in this project and their ports.",
        },
        {
            "id": "mfe",
            "size": "small",
            "title": "What is a micro-frontend?",
            "text": "What is a micro-frontend? How is the left sidebar loaded in this app?",
        },
        {
            "id": "kafka",
            "size": "small",
            "title": "What is Kafka?",
            "text": "What is Kafka, and which events does this app publish on chat and upload?",
        },
        {
            "id": "redis",
            "size": "small",
            "title": "What is Redis?",
            "text": "What is Redis, and how does this backend use it for refresh tokens?",
        },
        {
            "id": "hyd-places",
            "size": "small",
            "title": "Hyderabad visiting areas",
            "text": "What are the main visiting areas in Hyderabad? List Charminar, Golconda, Hussain Sagar, and nearby spots.",
        },
        {
            "id": "charminar",
            "size": "small",
            "title": "Charminar",
            "text": "Tell me about Charminar and the old city around Laad Bazaar.",
        },
        {
            "id": "bangalore",
            "size": "small",
            "title": "What about Bangalore?",
            "text": "What are the main visiting places in Bangalore? Include Cubbon Park, Lalbagh, Bangalore Palace, and UB City.",
        },
        {
            "id": "delhi",
            "size": "small",
            "title": "What about Delhi?",
            "text": "What should a visitor see in Delhi? Include India Gate, Qutub Minar, Red Fort, Humayun's Tomb, and Chandni Chowk.",
        },
        {
            "id": "kashmir-places",
            "size": "small",
            "title": "Places in Kashmir",
            "text": "What are well-known places to visit in Kashmir? Include Srinagar, Dal Lake, Gulmarg, Pahalgam, and Sonamarg.",
        },
        {
            "id": "kashmir-report",
            "size": "large",
            "title": "Report on Kashmir",
            "text": (
                "Write a short visitor report on Kashmir: geography, seasons, Dal Lake and Mughal gardens, "
                "Gulmarg and Pahalgam, food, and travel tips. Keep it factual and travel-focused. Short bullets."
            ),
        },
        {
            "id": "hyd-day",
            "size": "large",
            "title": "One-day Hyderabad visit",
            "text": (
                "Suggest a one-day Hyderabad visit covering Charminar, Chowmahalla, Golconda, "
                "and Hussain Sagar. Short bullets only, morning to evening."
            ),
        },
        {
            "id": "blr-day",
            "size": "large",
            "title": "One-day Bangalore visit",
            "text": (
                "Suggest a one-day Bangalore visit: Lalbagh in the morning, Cubbon Park and Vidhana Soudha, "
                "Bangalore Palace, and an evening in Church Street or UB City. Short bullets."
            ),
        },
        {
            "id": "delhi-day",
            "size": "large",
            "title": "One-day Delhi visit",
            "text": (
                "Suggest a one-day Delhi visit covering India Gate, Qutub Minar, Humayun's Tomb, "
                "and old Delhi food. Morning to evening, short bullets."
            ),
        },
        {
            "id": "hooks-long",
            "size": "large",
            "title": "Custom hooks vs Redux",
            "text": (
                "Explain custom hooks in React versus Redux. When is useChat / useDisclosure enough, "
                "and when would you add a store? Give a short example for a chat composer."
            ),
        },
        {
            "id": "node-long",
            "size": "large",
            "title": "Node.js vs FastAPI",
            "text": (
                "Compare Node.js (Express) with Python FastAPI for a chat API: event loop, "
                "JSON routes, JWT, and when each is a better fit. Short bullets."
            ),
        },
    ]
