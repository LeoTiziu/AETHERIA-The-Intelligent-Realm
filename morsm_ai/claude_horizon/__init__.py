"""MORSM-AI Claude Real Horizon (16CRH): Claude Code real como runtime; braços A_CLAUDE_NATIVE e B_HYBRID.

Origem registrada: a contabilidade de sessão estende `morsm_ai.long_horizon.tokens.SessionLedger` (15LH, congelado em 1.0.1) com a correção
do defeito D-LH2 (picos físico e lógico separados, sem fallback). O parser de transcript segue a regra de deduplicação por message.id
de `AETHERIA/aetheria/agent_usage.parse`. Nenhum módulo do 15LH é importado nem alterado.
Só biblioteca padrão (roda no Python do sistema).
"""
VERSION = "morsm_ai.claude_horizon-1.0.0"
NA = "NA_PROVIDER"
