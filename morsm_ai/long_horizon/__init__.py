"""MORSM-AI Long Horizon — otimização por sessão (15-LONG-HORIZON).

Camada nova sobre o projeto; não altera o Static (P11) congelado. Módulos:
config (YAML validado + SHA) · tokens (contabilidade lógica/física, NA_PROVIDER) · facts (ledger de fatos críticos) ·
memory (HOT/WARM/COLD, dedup, compressão sem perda, checkpoint, recuperação) · controller (orçamento e modos) ·
ood (Mahalanobis regularizado) · adapters (ProviderAdapter: Ollama executa; transcript do Claude Code só lê) ·
telemetry (eventos JSONL + resumo CSV) · harness (sessões longas reais no LLM local) · claude_transcripts (telemetria real).
"""
VERSION = "morsm_ai.long_horizon-1.0.0"
NA = "NA_PROVIDER"
