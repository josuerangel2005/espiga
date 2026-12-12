# [POO] Jerarquía de excepciones propia: DomainError hereda de ValueError y
# permite distinguir los errores de reglas de negocio del resto de fallos.
class DomainError(ValueError):
    """A business rule rejected the operation."""
