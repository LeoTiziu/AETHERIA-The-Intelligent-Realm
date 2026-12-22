"""Esquema dos eventos de telemetria do MORSM-AI (v1). Determinístico; usado para validar antes de gravar e para gerar TELEMETRY_SCHEMA.json.

Regras de separação (nunca misturar no mesmo campo):
- logical_*  : tokens contados pelo tokenizador/template lógico (Qwen2.5-Coder @2e1fd397) — exatos para o qwen, unidade de referência do projeto;
- provider_* : contagens reportadas pelo runtime/provedor (Ollama prompt_eval_count/eval_count);
- physical_* : medição física independente do provedor (não disponível hoje => null);
- *_est      : estimativas (sempre com o sufixo _est e/ou counterfactual=true).
Campo indisponível = null, nunca 0.
"""
from __future__ import annotations

SCHEMA_VERSION = "morsm.telemetry.v1"
ORIGINS = ("synthetic", "benchmark", "replay", "real_world")

EVENT_TYPES = ("request_received", "features_extracted", "routing_completed", "ood_scored", "candidate_actions_evaluated", "action_selected",
               "compression_completed", "recovery_used", "llm_started", "llm_completed", "quality_observed", "user_feedback", "adaptive_drift_check",
               "challenger_trained", "challenger_replayed", "promotion_gate_evaluated", "rollback_event", "version_changed", "shadow_decision")

ENVELOPE = {
    "schema_version": "versão do esquema (morsm.telemetry.v1)",
    "event_id": "UUID4 do evento",
    "event_type": "um de EVENT_TYPES",
    "request_id": "UUID4 da requisição (eventos de sistema usam 'system')",
    "run_id": "identificador da execução/lote",
    "ts_utc": "timestamp ISO-8601 UTC",
    "origin": "synthetic | benchmark | replay | real_world",
    "session_hash": "HMAC-SHA256 (sal local) do id de sessão, ou null",
    "project_hash": "HMAC-SHA256 (sal local) do id de projeto, ou null",
    "provider": "ollama | none",
    "model": "nome do modelo alvo, ou null",
    "model_digest": "digest do modelo, ou null",
    "runtime": "runtime e versão (ex.: ollama 0.x), ou null",
    "tokenizer": "tokenizador lógico e revisão",
    "policy": "política aplicada (P11, P11G, M0, …)",
    "static_version": "versão do MORSM-AI Static ativa",
    "adaptive_version": "versão do módulo Adaptive e modo",
    "feature_schema_version": "versão do esquema de features F1",
    "predictor_version": "SHA256 do preditor congelado",
    "ood_version": "versão do detector OOD (limiar + SHA)",
    "hardware_profile": "GPU/CPU efetivamente disponíveis",
    "payload": "objeto específico do tipo de evento",
}
REQUIRED = tuple(ENVELOPE)

# campos de payload documentados (dicionário de dados); valores ausentes = null
PAYLOAD_FIELDS = {
    "request_received": {"context_chars": "caracteres do contexto", "context_lines": "linhas", "context_words": "palavras", "question_chars": "caracteres da pergunta",
                         "question_words": "palavras da pergunta", "context_tokens_original_logical": "tokens lógicos do contexto original",
                         "question_tokens_logical": "tokens lógicos da pergunta", "system_tokens_logical": "tokens lógicos do system prompt D1",
                         "tool_schema_tokens": "tokens de schema de ferramenta (null: não aplicável)", "history_tokens": "tokens de histórico (null: não aplicável)",
                         "context_sha256": "hash do contexto bruto", "question_sha256": "hash da pergunta", "n_secrets_redacted": "segredos detectados e redigidos",
                         "case_id": "id do caso (benchmark/replay), ou null", "family_id": "família (benchmark/replay), ou null", "archetype": "arquétipo declarado (benchmark/replay), ou null",
                         "confirmatory": "true se o dado é confirmatório (nunca vira treino)", "train_eligible": "pode entrar no treino do Adaptive"},
    "features_extracted": {"feature_schema_version": "versão", "features": "vetor F1 completo (nome → valor)", "feature_time_ms": "tempo medido"},
    "routing_completed": {"kind": "tipo de contexto detectado", "size_bucket": "SMALL/MEDIUM/LARGE pelo tamanho lógico", "routing_time_ms": "tempo medido"},
    "ood_scored": {"mahalanobis_distance": "D² (Ledoit–Wolf)", "threshold": "limiar congelado", "ood_flag": "D² > limiar", "ood_zone": "IN (<0,75·thr) | NEAR | OOD",
                   "ood_reason": "texto", "covariance_version": "SHA do preditor (inclui a covariância)", "ood_time_ms": "tempo medido"},
    "candidate_actions_evaluated": {"candidates": "lista: action_id, predicted_quality, predicted_uncertainty, predicted_delta_vs_M0, quality_lcb, delta_lcb, predicted_tokens, "
                                                  "exact_logical_tokens, feasible_quality, feasible_noninferiority, feasible_cost, rejection_reason",
                                    "n_feasible": "ações viáveis", "prediction_time_ms": "tempo medido", "compression_time_ms": "renderização das 11 ações"},
    "action_selected": {"selected_action": "ação final", "selection_reason": "texto", "fallback_used": "bool", "fallback_type": "ood_m1 | infeasible_m0 | kind_m0 | degraded_m0 | null",
                        "fallback_reason": "texto", "recovery_enabled": "bool", "recovery_tokens_logical": "tokens lógicos do recovery", "prompt_sha256": "hash do prompt final",
                        "logical_input_tokens": "T_in lógico do prompt final", "M0_counterfactual_input_tokens": "T_in lógico do M0 (contrafactual)",
                        "M0_counterfactual_total_tokens_est": "M0 entrada + saída média estimada (contrafactual, estimado)", "counterfactual": "sempre true para os campos M0_*",
                        "tokens_saved_absolute_cf": "M0_cf − logical_input (contrafactual)", "tokens_saved_relative_cf": "razão", "context_reduction_absolute": "T_ctx_original − T_ctx_entregue",
                        "context_reduction_relative": "razão", "recovery_overhead_tokens": "tokens do recovery", "net_token_saving_cf": "economia líquida contrafactual",
                        "estimated_cost_without_morsm": "null sem tabela de preços", "estimated_cost_with_morsm": "idem", "estimated_cost_avoided": "idem",
                        "decision_time_ms": "tempo total MORSM (medido)", "shadow": "decisão do challenger em SHADOW (não aplicada), ou null"},
    "compression_completed": {"action": "ação", "T_context_original": "lógico", "T_context_delivered": "lógico", "compression_ratio": "entregue/original", "L0_verified": "bool/null"},
    "recovery_used": {"recovery_tokens_logical": "tokens", "n_chunks": "trechos recuperados"},
    "llm_started": {"model": "modelo", "num_ctx": "contexto", "cap": "saída máxima"},
    "llm_completed": {"status": "ok | error | timeout", "error": "texto", "provider_input_tokens": "prompt_eval_count", "provider_output_tokens": "eval_count",
                      "provider_total_tokens": "soma", "physical_input_tokens": "null (sem medição independente)", "physical_output_tokens": "null", "physical_total_tokens": "null",
                      "logical_output_tokens": "tokens lógicos da resposta", "logical_total_tokens": "entrada + saída lógicas", "llm_prefill_ms": "medido pelo runtime",
                      "llm_generation_ms": "medido pelo runtime", "llm_total_ms": "medido pelo runtime", "wall_ms": "medido pelo cliente", "tokens_per_second": "provider_output/geração",
                      "finish_reason": "stop | length", "response_sha256": "hash da resposta", "gpu_sample": "nvidia-smi (medido) ou null", "cpu_percent": "psutil (medido)",
                      "ram_used_gb": "psutil (medido)", "energy_wh_est": "estimativa (potência × tempo), null se sem potência", "unexpected_provider_fields": "campos inesperados"},
    "quality_observed": {"quality_value": "rótulo observado (0/1 ou escore), null se ausente", "quality_source": "exact_match | unit_tests | schema_validity | human | user_feedback | task_success | external",
                         "label_reliable": "bool"},
    "user_feedback": {"quality_value": "escore do usuário", "comment_sha256": "hash do comentário (texto não guardado)"},
    "adaptive_drift_check": {"report": "drift separado: feature/prediction/policy/quality/cost/ood"},
    "challenger_trained": {"version_id": "id", "record": "registro completo"},
    "challenger_replayed": {"version_id": "id", "metrics": "métricas do replay"},
    "promotion_gate_evaluated": {"version_id": "id", "gates": "G1–G12", "state": "PROMOTION_RECOMMENDED | REJECTED"},
    "rollback_event": {"from": "versão", "to": "versão", "dry_run": "bool", "ok": "bool"},
    "version_changed": {"from": "versão", "to": "versão", "reason": "texto"},
    "shadow_decision": {"challenger": "id", "action": "ação do challenger (não aplicada)", "p": "probabilidade calibrada", "agrees_with_champion": "bool"},
}


def validate(ev: dict) -> list[str]:
    errs = [f"falta {k}" for k in REQUIRED if k not in ev]
    if ev.get("schema_version") != SCHEMA_VERSION:
        errs.append("schema_version inválida")
    if ev.get("event_type") not in EVENT_TYPES:
        errs.append(f"event_type inválido: {ev.get('event_type')}")
    if ev.get("origin") not in ORIGINS:
        errs.append(f"origin inválida: {ev.get('origin')}")
    if not isinstance(ev.get("payload"), dict):
        errs.append("payload não é objeto")
    return errs


def json_schema() -> dict:
    env = {k: {"description": v} for k, v in ENVELOPE.items()}
    env["schema_version"]["const"] = SCHEMA_VERSION
    env["event_type"]["enum"] = list(EVENT_TYPES)
    env["origin"]["enum"] = list(ORIGINS)
    env["payload"]["type"] = "object"
    return {"$schema": "http://json-schema.org/draft-07/schema#", "title": "MORSM-AI telemetry event", "version": SCHEMA_VERSION, "type": "object",
            "required": list(REQUIRED), "properties": env,
            "payloads": {t: {"type": "object", "properties": {k: {"description": d} for k, d in PAYLOAD_FIELDS.get(t, {}).items()}} for t in EVENT_TYPES},
            "rules": ["campo indisponível = null (nunca 0)", "logical_/provider_/physical_/_est nunca no mesmo campo", "counterfactual=true marca todo valor contrafactual",
                      "probabilidade prevista nunca é rótulo observado", "conteúdo bruto só com flag explícita e após redação"]}
