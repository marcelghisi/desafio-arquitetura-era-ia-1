---
kind: phase
name: phase-03-resiliencia-e-modos
status: clean
issue_count: 0
sources_mtime:
  docs/phases/phase-03-resiliencia-e-modos/context.md: "2026-12-31T04:01:12+0100"
  docs/decisions/technical-decisions-resiliencia-e-modos.md: "2026-12-31T04:00:28+0100"
issues:
  - id: AMB-1
    status: resolved
    summary: "Resposta das features quando o gateway recusa a chave da aplicação"
    resolved_by: resiliencia-e-modos/TD-07
  - id: AMB-2
    status: resolved
    summary: "Preço por token dos modelos simulados não está definido"
    resolved_by: resiliencia-e-modos/TD-07
---

# phase-03-resiliencia-e-modos — Validation

## Findings

### Inconsistencies

_None._

### Ambiguities

_None._

### Missing Decisions

_None._

### Dependency Gaps

_None._

### Inherited Constraint Conflicts

_None._

### Unresolved Open Questions

_None._

### UI Coverage Gaps

_None._

## Resolved Issues

- **AMB-1** _(resolved_by resiliencia-e-modos/TD-07)_ — Resposta das features quando o gateway recusa a chave da aplicação: 503 com motivo genérico, e relatório em estado de falha. Revisão de 2026-12-31 na TD-07.
- **AMB-2** _(resolved_by resiliencia-e-modos/TD-07)_ — Preço por token dos modelos simulados: o da tabela do `provider-fake`. Revisão de 2026-12-31 na TD-07.
