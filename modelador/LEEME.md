# MOD EST

Crea un modelo IFC2X3 de estructura a partir de plantas en DWG, dentro de Trimble Connect.

- Lee una planta suelta o el plano completo, arma los elementos y advierte las contradicciones del plano. Si la tabla y el dibujo difieren, manda el dibujo.
- Contrasta el resultado con un IFC existente, si se marca uno.
- Guarda el IFC en la carpeta de modelos vecina a la de planos. No modifica los archivos originales.
- Requiere usuario autorizado (`../acceso.js`).

`refuerzo.js` y `ubicar.py` generan el acero de refuerzo; todavía no están conectados al panel.

No modela muros, escaleras ni tanques. Todo resultado es candidato hasta la revisión de un profesional.
