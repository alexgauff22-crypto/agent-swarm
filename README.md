# Factory — AI-Powered Freelance Lead & Proposal System

Multi-agent automation system that monitors freelance marketplaces, analyzes incoming projects with LLMs, and drafts personalized proposals — reducing manual lead-hunting time from hours to minutes.

## What It Does
- Scans freelance platforms for new projects matching a defined skill profile
- Routes each lead through an AI agent pipeline for relevance filtering
- Analyzes client needs and estimates realistic pricing/timeline
- Drafts a personalized, honest proposal (no fabricated case studies, no inflated claims)
- Sends results to Telegram with Approve/Reject controls for human-in-the-loop review

## Tech Stack
Python 3.12, aiogram (async Telegram bot), Google Gemini API, SQLite, systemd (process management), Playwright (browser automation for JS-heavy sources)

## Agent Pipeline
- **Scout / Collector** — gathers new listings from configured sources, deduplicates against history
- **Router** — LLM classifies project type, complexity, language; filters out irrelevant categories
- **Research** — analyzes client's underlying need, identifies risks/unknowns
- **Estimator** — calculates realistic price range and timeline based on scope
- **Proposal** — drafts the final response: opens with a specific detail from the brief, states real relevant experience only, ends with one clarifying question

## Design Principles
- **Honesty over conversion tricks** — the proposal agent is explicitly instructed to never fabricate case studies, clients, or results
- **Human approval required** — no message is sent without explicit operator confirmation
- **Source resilience** — designed to swap data sources as platform availability changes (multi-source architecture, not locked to one marketplace)

## Status
Actively running in production on a VPS via systemd. Currently being extended to additional freelance platforms.

## Contact
Open for freelance automation projects — Python, Telegram bots, AI integrations. Async communication preferred.
[Upwork profile] | [Telegram]
