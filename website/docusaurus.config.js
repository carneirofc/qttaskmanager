// @ts-check
// Docusaurus site configuration for the Qt Task Manager documentation.
// See https://docusaurus.io/docs/api/docusaurus-config

const {themes} = require('prism-react-renderer');

const GITHUB_URL = 'https://github.com/carneirofc/qttaskmanager';

/** @type {import('@docusaurus/types').Config} */
const config = {
  title: 'Qt Task Manager',
  tagline: 'A fast, read-only Windows task manager built with PySide6 and psutil',
  favicon: 'img/favicon.ico',

  // Where the site is served from (GitHub Pages project site).
  url: 'https://carneirofc.github.io',
  baseUrl: '/qttaskmanager/',

  organizationName: 'carneirofc',
  projectName: 'qttaskmanager',
  deploymentBranch: 'gh-pages',
  trailingSlash: false,

  onBrokenLinks: 'throw',

  markdown: {
    hooks: {
      onBrokenMarkdownLinks: 'warn',
    },
  },

  i18n: {
    defaultLocale: 'en',
    locales: ['en'],
  },

  presets: [
    [
      'classic',
      /** @type {import('@docusaurus/preset-classic').Options} */
      ({
        docs: {
          sidebarPath: require.resolve('./sidebars.js'),
          // Serve the docs at the site root (docs-only site, no blog).
          routeBasePath: '/',
          editUrl: `${GITHUB_URL}/tree/master/website/`,
        },
        blog: false,
        theme: {
          customCss: require.resolve('./src/css/custom.css'),
        },
      }),
    ],
  ],

  themeConfig:
    /** @type {import('@docusaurus/preset-classic').ThemeConfig} */
    ({
      colorMode: {
        respectPrefersColorScheme: true,
      },
      navbar: {
        title: 'Qt Task Manager',
        logo: {
          alt: 'Qt Task Manager logo',
          src: 'img/logo.svg',
        },
        items: [
          {
            type: 'docSidebar',
            sidebarId: 'docs',
            position: 'left',
            label: 'Docs',
          },
          {
            href: `${GITHUB_URL}/releases`,
            label: 'Download',
            position: 'right',
          },
          {
            href: GITHUB_URL,
            label: 'GitHub',
            position: 'right',
          },
        ],
      },
      footer: {
        style: 'dark',
        links: [
          {
            title: 'Docs',
            items: [
              {label: 'Introduction', to: '/'},
              {label: 'Installation', to: '/getting-started/installation'},
              {label: 'Feature guides', to: '/guides/processes'},
              {label: 'MCP server', to: '/mcp/overview'},
            ],
          },
          {
            title: 'Project',
            items: [
              {label: 'GitHub', href: GITHUB_URL},
              {label: 'Releases', href: `${GITHUB_URL}/releases`},
              {label: 'Issues', href: `${GITHUB_URL}/issues`},
            ],
          },
        ],
        copyright: `Built with Docusaurus. © ${new Date().getFullYear()} carneirofc.`,
      },
      prism: {
        theme: themes.github,
        darkTheme: themes.dracula,
        additionalLanguages: ['powershell', 'toml', 'bash', 'json', 'python'],
      },
    }),
};

module.exports = config;
