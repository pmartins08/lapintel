"""Metadados públicos de versão, compatibilidade e época de estado.

Política SemVer adotada a partir da V9.1:
- `MAJOR`: mudança arquitetural ou de contrato incompatível (ex.: V10).
- `MINOR`: fase funcional/observabilidade compatível concluída na linha V9.
- `PATCH`: hotfix isolado sem mudança de fase (ex.: `9.0.1`).

`VERSION` é a única versão exposta pelo runtime e workflows. `STATE_EPOCH`
identifica a geração do estado persistente; só muda quando existe migração ou
reset controlado de estado (mantém-se inalterado em `9.1.0` para preservar
histórico e aprendizagem de acesso).
"""

VERSION = "9.1.0"
STATE_EPOCH = "8.8.8-refresh-1"

COMPATIBLE_STATE_VERSIONS = frozenset(
    {
        "8.5",
        "8.6",
        "8.6.1",
        "8.7",
        "8.7.1",
        "8.8",
        "8.8.1",
        "8.8.2",
        "8.8.3",
        "8.8.4",
        "8.8.5",
        "8.8.6",
        "8.8.7",
        "8.8.8",
        "8.8.9",
        "9.0.0-beta.1",
        "9.0.0-beta.2",
        "9.0.0-beta.3",
        "9.0.0-beta.4",
        "9.0.0-beta.5",
        "9.0.0-beta.6",
        "9.0.0-beta.7",
        "9.0.0-beta.8",
        "9.0.0-beta.9",
        "9.0.0-beta.10",
        "9.0.0-beta.11",
        "9.0.0-beta.12",
        "9.0.0",
        "9.0.1",
        "9.1.0",
    }
)
