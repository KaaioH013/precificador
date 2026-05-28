# Screenshots (portfólio)

```powershell
cd C:\DEV\Precificador
npm init -y
npm install playwright
npx playwright install chromium
node scripts/capture-portfolio-screenshots.mjs
```

Opcional: subir API (`python run_precificador.py`) e capturar `http://localhost:8000/docs` manualmente.

Saída: `screenshots/01-precificador-ui.png`
