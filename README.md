# ✦ Clarity — AI Decision Coach

**Catch your cognitive blind spots before you commit.**

Clarity is a voice-first AI decision coach that detects 4 types of cognitive bias using emotion-aware analysis.

## 🏗 Architecture

```
User speaks → Modulate (voice emotion) → Claude (4 bias analyses) → Neo4j (pattern graph)
                                          ↕
                                    Yutori Research API
                                   (counter-arguments)
                                          ↕
                              Render Web Service + PostgreSQL
```

## 🔧 Sponsor Tools (4 sponsors, 5 services)

| Sponsor | Usage |
|---------|-------|
| **Modulate** | Voice transcription + emotion detection (stress, confidence, uncertainty) |
| **Yutori** | Research API for finding counter-arguments (confirmation bias) |
| **Neo4j** | Decision context graph — stores decisions, emotions, biases, patterns |
| **Render** ×2 | Web Service (FastAPI backend) + PostgreSQL (sessions, history) |

## 🧠 4 Bias Detection

1. **Framing Bias** — How are you framing the problem? Here are 3 alternative frames.
2. **Confirmation Bias** — Yutori researches counter-arguments you haven't considered.
3. **Emotional Reactivity** — Voice emotion from Modulate reveals if this is reactive.
4. **Overconfidence** — Drops your confidence 50% and shows the adjusted scenario.

## 🚀 Quick Start (Local)

```bash
# 1. Clone and install
cd clarity
pip install -r requirements.txt

# 2. Set up env
cp .env.example .env
# Edit .env with your API keys

# 3. Run
python main.py
# Open http://localhost:8000
```

## 🌐 Deploy to Render

1. Push to GitHub
2. Go to Render Dashboard → New Blueprint Instance
3. Point to your repo — it reads `render.yaml`
4. Add environment variables in Render dashboard
5. Done — 2 services deployed automatically

## 🔑 API Keys Needed

- **LLM** (required): use one of:
  - **Anthropic** (Claude): https://console.anthropic.com — set `ANTHROPIC_API_KEY`
  - **Google** (Gemini): https://aistudio.google.com/apikey — set `GEMINI_API_KEY` (Gemini is preferred if both are set)
- **Modulate** (you have access): Your hackathon API key
- **Yutori**: https://platform.yutori.com
- **Neo4j Aura** (free): https://neo4j.com/cloud/aura-free/

## 📁 Project Structure

```
clarity/
├── main.py                    # FastAPI app + routes
├── render.yaml                # Render blueprint (2 services)
├── requirements.txt
├── .env.example
├── backend/
│   ├── agents/
│   │   ├── bias_analyzer.py   # 4 Claude bias prompts
│   │   └── orchestrator.py    # Coordinates full flow
│   ├── services/
│   │   ├── modulate.py        # Voice + emotion API
│   │   ├── yutori.py          # Research API for counter-args
│   │   ├── neo4j_client.py    # Decision graph
│   │   └── db.py              # PostgreSQL sessions
│   └── models/
│       └── schemas.py         # Pydantic models
└── frontend/
    └── index.html             # Full UI (voice + chat + history)
```

## 🎤 Demo Script

1. **Record voice**: "I'm thinking about quitting my job to start a company..."
2. **Show emotion chips**: Modulate detects stress, confidence, excitement
3. **Bias report appears**: 4 sections with specific, actionable insights
4. **Switch to History tab**: Neo4j graph shows past decisions + patterns
5. **Chat follow-up**: Ask "What about my past patterns?" — references graph data
