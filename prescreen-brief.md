# Enterprise Compliance Document Q&A Service

## Overview
VeriComply Solutions provides software to help businesses manage their regulatory and compliance obligations. Our compliance officer clients spend dozens of hours each month manually sifting through dense policy documents (like SOC 2 reports, ISO 27001 standards, etc.) to answer specific questions for internal stakeholders and external auditors. This process is slow, tedious, and prone to human error. To address this, VeriComply wants to prototype a new AI-powered feature that allows users to 'chat' with their compliance documents.

Your task is to build a proof-of-concept web service that allows a user to upload a PDF document and then ask natural language questions about its content. You will build a simple Python backend that exposes a RESTful API for document management and querying. This backend will handle PDF parsing, content processing, and interacting with a Large Language Model (LLM) to generate answers. You are free to use any public LLM API; if you do not have access to a paid API key, you can either use a free alternative or simply mock the LLM interaction with a hardcoded response, focusing instead on the overall application architecture.

Alongside the backend, you will create a minimal frontend UI. This UI should provide a way for a user to upload a PDF and ask a question against it, displaying the answer from the backend. The frontend does not need to be polished or visually appealing; a basic HTML page with JavaScript that calls your API is sufficient. We are most interested in your backend design, API structure, and ability to deliver a complete, working end-to-end system.

## Deliverables
- A public GitHub repository or a single GitHub Gist URL containing your complete solution.
- A Python backend service exposing a RESTful API for PDF document upload and Q&A.
- A simple frontend application (e.g., plain HTML/CSS/JS or a basic React app) that consumes the backend API.
- A `README.md` file explaining your design choices, trade-offs, setup instructions, and how to run and test the application.
- Your AI assistant conversation log(s) (e.g., VS Code Copilot Chat export, Claude.ai conversation export) committed to the repository.

## Suggested tools / libraries
- Python 3.10+
- FastAPI or Flask for the API server
- A library for PDF text extraction (e.g., `pypdf`)
- A library for interacting with an LLM (e.g., `openai`, `langchain`, or `llama-index`)
- An in-memory vector store for embeddings (e.g., FAISS, ChromaDB)
- Plain HTML, CSS, and JavaScript with the `fetch` API for the frontend
- React with Vite (optional, for a more structured frontend)

## On AI assistants & follow-up
- We expect you to use AI assistants like GitHub Copilot or ChatGPT; please note in your README where and how you used them.
- As a required deliverable, please commit your AI assistant conversation log(s) to your repository.
- Be prepared to walk through your code and explain your design decisions and trade-offs in detail during the follow-up interview.
- Focus on a clean, working solution. We value simplicity and clarity over unnecessary complexity.

## How to submit
Reply to this email with **one** public GitHub repository or gist URL containing your solution.