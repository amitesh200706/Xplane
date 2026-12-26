# Retrievr frontend

The code workspace uses React and Vite. From this directory, use Node.js 22.12 or later and run:

```sh
npm ci
npm run dev
```

Open the local URL printed by Vite (normally http://localhost:3000). Follow the [repository setup](../../README.md) to start FastAPI. Requests use http://localhost:8000 by default. Set `VITE_API_URL` in a local environment file to use another API origin.

## Where to make changes

- `src/App.jsx` owns the project ID, indexed file list, active file and persisted preferences.
- `src/components/` contains the import panel, project settings, code reader and shared icons.
- `src/api.js` handles all FastAPI requests and maps upload responses to source entries.
- `src/selection.js` converts browser selections to the line and column coordinates expected by the backend. `src/highlight.js` tokenizes displayed source.
- `src/index.css` contains the theme variables, layout, component styles and mobile breakpoints.

## Checking a change

Run `npm run build` for a production build and `npm run preview` to serve it locally. With FastAPI running, import a source file, select a few lines and request an explanation. Import a folder containing nested files and open two files in turn to check relative paths. The file list lives in memory. Starting a new project creates a fresh indexing scope.
