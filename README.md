# Pronóstico de caudales · Río Colorado–Maipo

Sitio estático para consultar una estimación horaria de caudal a 24 horas en el punto **Río Colorado antes de la confluencia con Río Maipo**. La carpeta está preparada para publicarse con GitHub Pages; GitHub Actions descarga forzantes GFS, genera el pronóstico y publica el resultado cada seis horas y cuando se ejecuta manualmente.

## Qué hace esta primera versión

1. Consulta precipitación horaria del pronóstico global GFS mediante la API de Open-Meteo para dos puntos representativos de la subcuenca.
2. Promedia la lluvia y estima lluvia efectiva con SCS-CN.
3. Enruta el volumen con un hidrograma triangular conceptual y un caudal base inicial de 10 m³/s.
4. Escribe `site/data/forecast.json` y publica la página.

El modelo es un prototipo sin calibrar y **no equivale a la corrida acoplada WRF/WRF-Hydro**. Usa supuestos de área (500 km²), CN (75), retardo (4 h) y baseflow (10 m³/s). No incluye nieve/deshielo, humedad antecedente, embalses ni verificación contra aforos. No debe usarse para alertas o decisiones operativas.

## Publicar en GitHub Pages

1. Crear un repositorio GitHub para esta carpeta y subir su contenido a la rama `main`.
2. En **Settings → Pages → Build and deployment**, elegir **GitHub Actions** como fuente.
3. Ejecutar el workflow **Actualizar pronóstico y publicar sitio** desde la pestaña **Actions**. También corre con cada push a `main` y cada seis horas.
4. Abrir la URL que aparece en el entorno `github-pages` al terminar la ejecución.

No requiere secretos ni tokens de API. La ejecución programada está fijada en UTC y GitHub puede retrasarla cuando hay alta carga.

## Ajustes

Editar `config.json` para cambiar la cuenca, los puntos meteorológicos, horizonte o parámetros hidrológicos. Los puntos están expresados en WGS84 y corresponden a dos ubicaciones del dominio del Colorado–Maipo. Mantener parámetros dentro de rangos razonables y documentar las calibraciones.

Para ejecutar manualmente el generador con Python 3.10 o superior:

```powershell
python scripts/build_forecast.py
```

## Datos y atribución

- Precipitación pronosticada: [Open-Meteo GFS API](https://open-meteo.com/en/docs/gfs-api), basada en el pronóstico global GFS de NOAA. Se requiere atribuir a Open-Meteo al reutilizar los datos.
- Publicación: [GitHub Pages con GitHub Actions](https://docs.github.com/en/pages/getting-started-with-github-pages/using-custom-workflows-with-github-pages).
