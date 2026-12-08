# ADR-0001: Todo el procesamiento es local, sin APIs en la nube

- **Estado:** Aceptada
- **Fecha:** 2026-12-03

## Contexto
La entrada son conversaciones y notas de voz privadas que incluyen a terceros que no han dado su
consentimiento para que un servicio externo procese sus datos. Las APIs de transcripción y de modelos de
lenguaje en la nube son más rápidas y precisas, pero enviarles los datos supondría una cesión a un encargado
de tratamiento (RGPD, art. 28) y un riesgo de filtración o de retención.

## Decisión
Transcripción, OCR y extracción se ejecutan en el ordenador del usuario. La única conexión de red es la
descarga inicial de los pesos del modelo desde Hugging Face.

## Alternativas consideradas
- **API de Whisper u otro servicio de voz:** más rápida, pero envía grabaciones de terceros.
- **Modelo de lenguaje en la nube para la extracción:** mejor comprensión de ironía y contexto, pero
  enviaría conversaciones enteras.
- **Modo híbrido opcional:** se descarta en la v1 porque abre la puerta a enviar datos por error.

## Consecuencias
- (+) No hay riesgo de cesión de datos, funciona sin conexión y no cuesta nada usarla.
- (−) En CPU es lenta (RTF ≈ 2 con `large-v3`). Se compensa con caché, reanudación y la elección de modelo
  medida en el benchmark (ADR-0002, ADR-0004).
- (−) OCR y detección de caras dependen de Apple Vision (solo macOS). Está pendiente añadir un OCR
  multiplataforma.
