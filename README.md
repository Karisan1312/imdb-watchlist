# IMDB watchlist – Statisk Nuvio-katalog

Et enkeltstående, statisk Stremio/Nuvio-katalog med **57 film** fra din eksporterede IMDb Watchlist (TV-serier er filtreret fra).

## Udgivelse på GitHub Pages

1. Opret et nyt **Public** repository på GitHub (f.eks. `imdb-watchlist`) på <https://github.com/new>.
2. Push denne mappe til `main`-branchen (eller upload filerne direkte via GitHub i browseren).
3. Gå til **Settings → Pages** i dit GitHub-repository.
4. Under **Build and deployment** vælges **Deploy from a branch**, branch `main` og mappe `/ (root)` → klik **Save**.
5. Efter ~1 minut er dit katalog live på:
   - Oversigtsside: `https://<dit-brugernavn>.github.io/<repo-navn>/`
   - Manifest-URL til Nuvio: `https://<dit-brugernavn>.github.io/<repo-navn>/manifest.json`

## Tilføj i Nuvio (PC & TV)

1. Åbn **Nuvio** (eller Nuvio web-dashboardet) og gå til **Addons**.
2. Indsæt URL'en til `manifest.json`:
   `https://<dit-brugernavn>.github.io/<repo-navn>/manifest.json`
3. Aktivér/synkronisér din profil — nu vises **IMDB watchlist** både på PC og TV.
