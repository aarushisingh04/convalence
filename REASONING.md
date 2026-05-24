# Sentiment Analytics Engine Reasoning

![Sentiment Analytics Engine Architecture](architecture.png)

## Goal

PMs who rely on AI agents are often flying blind. Support tickets get triaged, but the conversations themselves, where users signal frustration, confusion, and unmet needs in natural language, mostly go unread. This system makes those signals legible at scale: automatic topic clustering, sentiment tracking, and LLM-generated summaries that surface patterns like refund friction, onboarding confusion, or hidden feature demand without anyone writing a query.

I assumed a support-style conversation schema with `session_id`, `agent_id`, and ordered turns. That is enough structure to validate payloads, persist raw transcripts, embed user intent, and support later drill-down.

## Architecture

The split is deliberate:

- ingestion stays fast and returns `202 Accepted`
- Kafka decouples API traffic from heavier downstream work
- Postgres stores the durable system of record
- Qdrant serves semantic search and vector export for clustering
- the query layer stays small and demo-friendly

## Database Choices

### Postgres

I used Postgres for structured conversation data, cluster metadata, and clustering runs.

Why it fits:

- transcripts need durable storage and transactional updates
- PM-facing queries need filtering, joins, and ordering
- JSONB handles nested turns without forcing a fully rigid schema
- it is easy to run locally and still feels production-credible

### Qdrant

I used Qdrant for embeddings and semantic retrieval.

Why it fits:

- `GET /search` needs vector similarity search
- clustering needs bulk vector export before HDBSCAN
- Qdrant's scroll API makes full-vector retrieval straightforward, which is the main practical reason I preferred it over `pgvector`
- it keeps vector search concerns separate from relational storage

## Clustering and Modeling Choices

### User-only embedding text

Embeddings use flattened user turns only. Assistant replies often contain repetitive support language that weakens the real problem signal. Preserving full turns in Postgres still allows transcript drill-down when needed.

### Sentiment

I used VADER for sentiment.

Why:

- very fast on CPU
- no extra model-serving complexity
- good enough for a weekend submission where the main value is system design and signal flow

### Embeddings

I used `text-embedding-3-small`.

Why:

- strong quality on short support conversations
- low cost for repeated development and demo runs
- easy hosted API with no local inference setup

### Clustering

I used UMAP followed by HDBSCAN.

Why:

- conversation topics do not fall into neat, fixed-size groups
- HDBSCAN handles variable-density clusters and can leave out noise
- UMAP makes density-based clustering more stable on high-dimensional embeddings
- this combination is standard enough to be defensible and flexible enough to be useful

Concretely, I used UMAP before clustering and tuned HDBSCAN with a small `min_cluster_size` for the demo dataset. In the implementation, the reducer and clustering settings are chosen to stay stable on the provided 50-conversation fixture while still reflecting the intended production shape of UMAP followed by density-based clustering.

### Labeling

I used OpenAI for cluster summarization and kept embeddings and labeling on the same provider.

Why:

- I wanted one API key and one hosted provider for the reviewer
- `gpt-4o-mini` is enough for short PM-facing summaries
- the resulting repo is easier to run than a mixed-provider setup

The original plan used Claude Haiku for labeling. I switched to `gpt-4o-mini` to reduce setup friction and keep the submission on a single provider. In a production version, I would benchmark Haiku again because it is a strong fit for short, repetitive summarization jobs like this.

Each cluster stores:

- a short label for list views
- a fuller insight for PM consumption

## API Design

The API surface is intentionally small:

- `POST /conversations`
- `GET /insights`
- `GET /clusters/{id}/conversations`
- `GET /search`

That is enough to prove value without drifting into frontend work. For this assignment, usable APIs plus strong docs are a better tradeoff than building a dashboard.

## Why I Rejected Alternatives

### Postgres alternatives

- SQLite: too lightweight for a pipeline-shaped system and weak as a signal for concurrency or growth
- MongoDB: flexible, but JSONB in Postgres already covers the transcript use case while preserving stronger query ergonomics
- ClickHouse: excellent analytical engine, but unnecessary complexity for this scale

### Vector store alternatives

- pgvector: attractive for simplicity, but I wanted a clearer separation between relational and vector concerns plus an easier bulk-vector workflow
- Pinecone: good product, but adds an external SaaS dependency to a repo that should run locally
- Weaviate: broader platform than needed for a crisp weekend submission

### Clustering alternatives

- K-Means: requires choosing `K` up front and forces every point into a cluster
- DBSCAN: less flexible than HDBSCAN for variable-density topics
- BERTopic: a strong option, but it wraps much of the same stack and hides choices I wanted to explain directly
- LDA: weaker fit for semantic embeddings and modern support-style text

### Model alternatives

- local embedding models: appealing for cost control, but worse tradeoff for a quick, portable submission
- larger hosted models: higher cost without meaningfully improving a short demo dataset
- separate labeling provider: not worth the extra setup burden for the reviewer

## What I Would Do With a Month

Given more time, I would improve the system in this order:

1. move from full rerun clustering to incremental clustering on new points only
2. add cluster drift detection so the system can flag when an issue is splitting, merging, or newly emerging
3. push alerts or webhooks when a fast-growing negative cluster crosses a threshold, instead of relying only on polling
4. add structured metrics for ingest rate, queue lag, embedding throughput, cluster counts, and cluster churn
5. add dead-letter and retry handling around Kafka and external API calls
6. add Alembic migrations and prebuilt Docker images once the product shape is stable

At sufficient scale, for example 500K conversations per day, the most valuable upgrade is not just stronger infrastructure. It is moving from reactive clustering to predictive alerting, where the system flags a fast-growing negative cluster before it becomes a top issue for the PM team.

## What This System Gets Wrong On Purpose

The biggest deliberate shortcut is full rerun clustering. Each clustering run can produce new cluster IDs, which means external references to a cluster are not stable over time. I kept that tradeoff because incremental clustering is much harder to implement correctly, and the assignment is better served by a simple, explainable pipeline than by a partially correct incremental one.

That shortcut has a real product consequence. If PMs started sharing cluster links or building workflows around a specific cluster ID, those links should not break on the next run. In a production version, stabilizing cluster identity would be an early priority not just for cost or compute efficiency, but because people build habits and decisions around stable artifacts.

## Closing View

The point of this submission is not to mimic a fully hardened production platform. It is to show judgment.

The repo demonstrates:

- a sensible asynchronous architecture
- clear separation of storage concerns
- reasonable model and algorithm choices
- usable APIs
- explicit tradeoffs

That is the bar I optimized for. Simpler and easier is better here, as long as the reasoning is strong and the system actually works.
