# Qt Task Manager — documentation site

This folder holds the [Docusaurus](https://docusaurus.io/) site published to
<https://carneirofc.github.io/qttaskmanager/>.

## Local development

```bash
cd website
npm install
npm start        # dev server with hot reload at http://localhost:3000/qttaskmanager/
```

## Build the static site

```bash
npm run build    # output in website/build
npm run serve    # preview the production build locally
```

## Deployment

Pushing changes under `website/` to `master` triggers
`.github/workflows/docs.yml`, which builds this site and publishes it to GitHub
Pages. The one-time repository setup is **Settings → Pages → Source = GitHub
Actions**.

Content lives in `docs/`; navigation order is defined in `sidebars.js`; global
configuration (URL, navbar, footer) is in `docusaurus.config.js`.
