// @ts-check
// Explicit sidebar so the reading order matches the product's tab order.

/** @type {import('@docusaurus/plugin-content-docs').SidebarsConfig} */
const sidebars = {
  docs: [
    'intro',
    {
      type: 'category',
      label: 'Getting started',
      collapsed: false,
      items: [
        'getting-started/installation',
        'getting-started/running',
        'getting-started/ui-tour',
      ],
    },
    {
      type: 'category',
      label: 'Feature guides',
      items: [
        'guides/processes',
        'guides/connections',
        'guides/threats',
        'guides/disk-cleanup',
        'guides/appdata',
        'guides/registry',
        'guides/broken-links',
        'guides/settings-themes',
      ],
    },
    {
      type: 'category',
      label: 'MCP server',
      items: [
        'mcp/overview',
        'mcp/connect-an-agent',
        'mcp/tools-reference',
        'mcp/human-in-the-loop',
      ],
    },
    {
      type: 'category',
      label: 'Reference',
      items: [
        'reference/architecture',
        'reference/building',
        'reference/contributing',
        'changelog',
      ],
    },
  ],
};

module.exports = sidebars;
