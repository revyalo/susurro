# ADR-0007: Privacidad por diseño: permiso explícito, minimización y redacción

- **Estado:** Aceptada
- **Fecha:** 2026-12-03

## Contexto
La herramienta trata datos personales de terceros: voz, imágenes y opiniones. Aunque sea para uso
personal, tiene que dificultar el mal uso y evitar que salgan datos que no hacen falta.

## Decisión
- **Permiso explícito:** sin `permiso_audios = true` no se transcribe nada, y solo se procesan los
  `emisores_autorizados`.
- **Minimización:**
  - los stickers no se procesan;
  - las imágenes con caras y sin texto pertinente se excluyen;
  - de lo pertinente solo se guarda el texto;
  - no se guarda el OCR de lo excluido.
- **Redacción:** direcciones, teléfonos, correos y enlaces se eliminan de los fragmentos.
- **Alcance limitado:** el perfil recoge gustos. No hay análisis sentimental, psicológico ni de
  relaciones.
- **Fuera del repositorio:** `data/`, `output/`, la configuración local y la curación están en
  `.gitignore`.
- **Borrado:** `susurro purgar` elimina todo lo procesado.

## Alternativas consideradas
- **Cifrar los datos en reposo:** aporta poco en un equipo personal ya cifrado (FileVault) y complica la
  revisión manual.

## Consecuencias
- (+) Las garantías se pueden verificar: hay tests extremo a extremo y basados en propiedades que
  comprueban que no se filtran teléfonos ni correos y que `purgar` lo borra todo.
- (−) La redacción por expresiones regulares no es perfecta (por ejemplo, con nombres propios). Por eso la
  documentación pide no compartir los informes.
