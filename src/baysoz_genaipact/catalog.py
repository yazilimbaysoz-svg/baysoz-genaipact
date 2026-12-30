"""GenAI semantic-convention v0.1.0 catalog — Baysöz Labs <baysozlabs@proton.me>."""

from __future__ import annotations

ATTRIBUTE_TYPES: dict[str, str] = {
    "gen_ai.agent.description": "string",
    "gen_ai.agent.id": "string",
    "gen_ai.agent.invocation.root": "bool",
    "gen_ai.agent.name": "string",
    "gen_ai.agent.version": "string",
    "gen_ai.conversation.compacted": "bool",
    "gen_ai.conversation.id": "string",
    "gen_ai.data_source.id": "string",
    "gen_ai.embeddings.dimension.count": "int",
    "gen_ai.evaluation.explanation": "string",
    "gen_ai.evaluation.name": "string",
    "gen_ai.evaluation.score.label": "string",
    "gen_ai.evaluation.score.value": "double",
    "gen_ai.input.messages": "any",
    "gen_ai.input.messages_ref": "string",
    "gen_ai.main_agent.description": "string",
    "gen_ai.main_agent.id": "string",
    "gen_ai.main_agent.name": "string",
    "gen_ai.memory.query.text": "string",
    "gen_ai.memory.query.text_ref": "string",
    "gen_ai.memory.record.count": "int",
    "gen_ai.memory.record.id": "string",
    "gen_ai.memory.records": "any",
    "gen_ai.memory.records_ref": "string",
    "gen_ai.memory.store.id": "string",
    "gen_ai.operation.name": "string",
    "gen_ai.output.messages": "any",
    "gen_ai.output.messages_ref": "string",
    "gen_ai.output.type": "string",
    "gen_ai.prompt.name": "string",
    "gen_ai.prompt.variables": "any",
    "gen_ai.prompt.variables_ref": "string",
    "gen_ai.prompt.version": "string",
    "gen_ai.provider.name": "string",
    "gen_ai.realtime_session.id": "string",
    "gen_ai.request.choice.count": "int",
    "gen_ai.request.encoding_formats": "string[]",
    "gen_ai.request.frequency_penalty": "double",
    "gen_ai.request.max_tokens": "int",
    "gen_ai.request.model": "string",
    "gen_ai.request.presence_penalty": "double",
    "gen_ai.request.previous_response.id": "string",
    "gen_ai.request.reasoning.level": "string",
    "gen_ai.request.seed": "int",
    "gen_ai.request.service_tier": "string",
    "gen_ai.request.stop_sequences": "string[]",
    "gen_ai.request.stream": "bool",
    "gen_ai.request.stream_cursor": "string",
    "gen_ai.request.temperature": "double",
    "gen_ai.request.top_k": "int",
    "gen_ai.request.top_p": "double",
    "gen_ai.response.cached": "bool",
    "gen_ai.response.finish_reasons": "string[]",
    "gen_ai.response.id": "string",
    "gen_ai.response.model": "string",
    "gen_ai.response.service_tier": "string",
    "gen_ai.response.status": "string",
    "gen_ai.response.time_to_first_chunk": "double",
    "gen_ai.retrieval.documents": "any",
    "gen_ai.retrieval.documents_ref": "string",
    "gen_ai.retrieval.query.text": "string",
    "gen_ai.retrieval.query.text_ref": "string",
    "gen_ai.retrieval.top_k": "int",
    "gen_ai.skill.description": "string",
    "gen_ai.skill.name": "string",
    "gen_ai.skill.resource.name": "string",
    "gen_ai.skill.source.uri": "string",
    "gen_ai.system_instructions": "any",
    "gen_ai.system_instructions_ref": "string",
    "gen_ai.token.modality": "string",
    "gen_ai.tool.call.arguments": "any",
    "gen_ai.tool.call.arguments_ref": "string",
    "gen_ai.tool.call.id": "string",
    "gen_ai.tool.call.result": "any",
    "gen_ai.tool.call.result_ref": "string",
    "gen_ai.tool.definitions": "any",
    "gen_ai.tool.definitions_ref": "string",
    "gen_ai.tool.description": "string",
    "gen_ai.tool.name": "string",
    "gen_ai.tool.type": "string",
    "gen_ai.transfer.mode": "string",
    "gen_ai.transfer.target.name": "string",
    "gen_ai.usage.audio.cache_read.input_tokens": "int",
    "gen_ai.usage.audio.input_tokens": "int",
    "gen_ai.usage.audio.output_tokens": "int",
    "gen_ai.usage.cache_read.input_tokens": "int",
    "gen_ai.usage.cache_write.input_tokens": "int",
    "gen_ai.usage.image.cache_read.input_tokens": "int",
    "gen_ai.usage.image.input_tokens": "int",
    "gen_ai.usage.image.output_tokens": "int",
    "gen_ai.usage.input_tokens": "int",
    "gen_ai.usage.output_tokens": "int",
    "gen_ai.usage.reasoning.output_tokens": "int",
    "gen_ai.usage.text.cache_read.input_tokens": "int",
    "gen_ai.usage.text.input_tokens": "int",
    "gen_ai.usage.text.output_tokens": "int",
}

TOKEN_ATTRIBUTES: frozenset[str] = frozenset(
    key for key, kind in ATTRIBUTE_TYPES.items() if kind == "int" and key.endswith("_tokens")
)

INFERENCE_OPERATIONS: frozenset[str] = frozenset(
    {"chat", "generate_content", "text_completion", "realtime_inference", "embeddings"}
)
CANONICAL_TOKEN_OPERATIONS: frozenset[str] = INFERENCE_OPERATIONS - {"embeddings"}

WELL_KNOWN_OPERATIONS: frozenset[str] = frozenset(
    {
        "chat",
        "create_agent",
        "create_memory",
        "create_memory_store",
        "delete_memory",
        "delete_memory_store",
        "embeddings",
        "execute_tool",
        "fetch_response",
        "generate_content",
        "invoke_agent",
        "invoke_runner",
        "invoke_workflow",
        "plan",
        "realtime_inference",
        "retrieval",
        "search_memory",
        "text_completion",
        "update_memory",
        "upsert_memory",
        "user_speech",
    }
)

WELL_KNOWN_PROVIDERS: frozenset[str] = frozenset(
    {
        "anthropic",
        "aws.bedrock",
        "azure.ai.inference",
        "azure.ai.openai",
        "cohere",
        "deepseek",
        "gcp.gemini",
        "gcp.gen_ai",
        "gcp.vertex_ai",
        "groq",
        "ibm.watsonx.ai",
        "mistral",
        "moonshot_ai",
        "ollama",
        "openai",
        "oracle_cloud.generative_ai",
        "perplexity",
        "x_ai",
    }
)

WELL_KNOWN_SPANS: frozenset[str] = frozenset(
    {
        "gen_ai.client.embeddings",
        "gen_ai.client.inference",
        "gen_ai.client.invoke_agent",
        "gen_ai.create_agent.client",
        "gen_ai.execute_tool",
        "gen_ai.fetch_response.client",
        "gen_ai.invoke_agent.internal",
        "gen_ai.memory.client",
        "gen_ai.plan.internal",
        "gen_ai.realtime_inference.client",
        "gen_ai.retrieval",
        "gen_ai.user_speech.internal",
    }
)

DEPRECATED_SPANS: frozenset[str] = frozenset({"gen_ai.retrieval.client"})

REMOVED_ATTRIBUTES: dict[str, str] = {
    "gen_ai.workflow.name": "replaced by gen_ai.agent.name in v0.1.0",
    "gen_ai.token.type": "removed in v0.1.0; use modality-specific usage attributes",
    "gen_ai.system": "replaced by gen_ai.provider.name in v0.1.0",
    "gen_ai.prompt": "legacy content attribute; use gen_ai.input.messages",
    "gen_ai.completion": "legacy content attribute; use gen_ai.output.messages",
    "gen_ai.request.model.name": "legacy alias; use gen_ai.request.model",
    "gen_ai.usage.prompt_tokens": "legacy alias; use gen_ai.usage.input_tokens",
    "gen_ai.usage.completion_tokens": "legacy alias; use gen_ai.usage.output_tokens",
    "gen_ai.agent.id.internal": "removed in v0.1.0 for in-process agent spans",
}

POSITIVE_ONLY_BOOLEANS: frozenset[str] = frozenset(
    {
        "gen_ai.response.cached",
        "gen_ai.agent.invocation.root",
        "gen_ai.conversation.compacted",
    }
)

CONTENT_ATTRIBUTES: frozenset[str] = frozenset(
    {
        "gen_ai.input.messages",
        "gen_ai.output.messages",
        "gen_ai.system_instructions",
        "gen_ai.tool.definitions",
        "gen_ai.tool.call.arguments",
        "gen_ai.tool.call.result",
        "gen_ai.retrieval.query.text",
        "gen_ai.retrieval.documents",
        "gen_ai.memory.query.text",
        "gen_ai.memory.records",
        "gen_ai.prompt.variables",
    }
)

CONTENT_REF_ATTRIBUTES: frozenset[str] = frozenset(
    {f"{name}_ref" for name in CONTENT_ATTRIBUTES}
)

MULTIMODALITY: tuple[str, ...] = ("text", "image", "audio")

INPUT_MODALITY_TOTAL: dict[str, str] = {
    modality: f"gen_ai.usage.{modality}.input_tokens" for modality in MULTIMODALITY
}
OUTPUT_MODALITY_TOTAL: dict[str, str] = {
    modality: f"gen_ai.usage.{modality}.output_tokens" for modality in MULTIMODALITY
}
INPUT_MODALITY_CACHE_READ: dict[str, str] = {
    modality: f"gen_ai.usage.{modality}.cache_read.input_tokens"
    for modality in MULTIMODALITY
}

WELL_KNOWN_FINISH_REASONS: frozenset[str] = frozenset(
    {"stop", "length", "error", "interrupted", "tool_calls", "content_filter"}
)
WELL_KNOWN_OUTPUT_TYPES: frozenset[str] = frozenset({"text", "json", "image", "speech"})
WELL_KNOWN_TOOL_TYPES: frozenset[str] = frozenset({"function", "extension", "datastore"})
WELL_KNOWN_MODALITIES: frozenset[str] = frozenset({"text", "image", "audio"})
WELL_KNOWN_RESPONSE_STATUSES: frozenset[str] = frozenset(
    {"cancelled", "completed", "failed", "in_progress"}
)

KNOWN_METRICS: frozenset[str] = frozenset(
    {
        "gen_ai.client.embeddings.duration",
        "gen_ai.client.embeddings.operation.input_tokens",
        "gen_ai.client.inference.duration",
        "gen_ai.client.inference.operation.input_tokens",
        "gen_ai.client.inference.operation.output_tokens",
        "gen_ai.client.inference.time_per_output_chunk",
        "gen_ai.client.inference.time_to_first_chunk",
        "gen_ai.client.inference.usage.cache_read.input_tokens",
        "gen_ai.client.inference.usage.cache_write.input_tokens",
        "gen_ai.client.inference.usage.input_tokens",
        "gen_ai.client.inference.usage.output_tokens",
        "gen_ai.client.inference.usage.reasoning.output_tokens",
        "gen_ai.client.invoke_agent.duration",
        "gen_ai.client.operation.duration",
        "gen_ai.execute_tool.duration",
        "gen_ai.invoke_agent.duration",
        "gen_ai.invoke_agent.inference_calls",
        "gen_ai.invoke_agent.tool_calls",
        "gen_ai.retrieval.duration",
        "gen_ai.server.request.duration",
        "gen_ai.server.time_per_output_token",
        "gen_ai.server.time_to_first_token",
    }
)

REMOVED_METRICS: dict[str, str] = {
    "gen_ai.client.token.usage": "replaced by separate input/output token usage counters in v0.1.0"
}

USAGE_COUNTERS: frozenset[str] = frozenset(
    {
        "gen_ai.client.inference.usage.input_tokens",
        "gen_ai.client.inference.usage.output_tokens",
        "gen_ai.client.inference.usage.cache_read.input_tokens",
        "gen_ai.client.inference.usage.cache_write.input_tokens",
    }
)

CAPTURE_POLICIES: frozenset[str] = frozenset(
    {"NO_CONTENT", "SPAN_ONLY", "EVENT_ONLY", "SPAN_AND_EVENT"}
)

FORBIDDEN_AGENT_NAME_DEFAULTS: frozenset[str] = frozenset(
    {"stategraph", "agent", "default", "workflow", "chain", "llm", "graph"}
)
