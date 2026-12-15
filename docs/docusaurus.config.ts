import type * as Preset from '@docusaurus/preset-classic'
import type { Config } from '@docusaurus/types'
import { footerCopyright, versionChip } from '@rtorcato/shared-docs'
import { themes as prismThemes } from 'prism-react-renderer'

// The html-valued helpers (version chip, footer about) bypass Docusaurus's link
// rewriting, so they need the base URL spelled out.
const BASE_URL = '/py-common/'
const REPO = 'rtorcato/py-common'
const TAGLINE = 'Python helpers for building CLIs and AI media tools quicker.'

/** Shown only when GitHub can't be reached at build time (e.g. a rate-limited runner). */
const FALLBACK_VERSION = '0.2.0'

const semver = /^v(\d+)\.(\d+)\.(\d+)$/

/**
 * The newest `vX.Y.Z` tag, read from the GitHub API at build time: CI checks out
 * shallow, without tags, so `git describe` is not an option. py-common is not on PyPI: it is vendored from a git tag, so the tag is the release.
 */
async function latestVersion(): Promise<string> {
	try {
		const token = process.env.GITHUB_TOKEN ?? process.env.GH_TOKEN
		const res = await fetch(`https://api.github.com/repos/${REPO}/tags?per_page=100`, {
			headers: {
				Accept: 'application/vnd.github+json',
				...(token ? { Authorization: `Bearer ${token}` } : {}),
			},
			signal: AbortSignal.timeout(10_000),
		})
		if (!res.ok) throw new Error(`GitHub API ${res.status}`)
		const tags = ((await res.json()) as Array<{ name: string }>)
			.map((t) => ({ name: t.name, m: semver.exec(t.name) }))
			.filter((t): t is { name: string; m: RegExpExecArray } => t.m !== null)
			.sort((a, b) => {
				for (let i = 1; i <= 3; i++) {
					const d = Number(b.m[i]) - Number(a.m[i])
					if (d !== 0) return d
				}
				return 0
			})
		if (tags[0]) return tags[0].name.slice(1)
	} catch (error) {
		console.warn(`latestVersion: ${(error as Error).message}; using ${FALLBACK_VERSION}`)
	}
	return FALLBACK_VERSION
}

const config = async (): Promise<Config> => {
	const version = await latestVersion()
	return {
		title: 'py-common',
		tagline: TAGLINE,
		favicon: 'img/favicon.svg',

		url: 'https://docs.torcato.dev',
		baseUrl: BASE_URL,

		organizationName: 'rtorcato',
		projectName: 'py-common',

		customFields: { version },

		onBrokenLinks: 'warn',

		markdown: {
			format: 'detect',
			hooks: {
				onBrokenMarkdownLinks: 'warn',
			},
		},

		i18n: {
			defaultLocale: 'en',
			locales: ['en'],
		},

		headTags: [
			{
				// headTags hrefs are raw: the baseUrl prefix is NOT added for you.
				tagName: 'link',
				attributes: {
					rel: 'apple-touch-icon',
					sizes: '512x512',
					href: `${BASE_URL}img/favicon-512.png`,
				},
			},
			{
				tagName: 'link',
				attributes: { rel: 'preconnect', href: 'https://fonts.googleapis.com' },
			},
			{
				tagName: 'link',
				attributes: {
					rel: 'preconnect',
					href: 'https://fonts.gstatic.com',
					crossorigin: 'anonymous',
				},
			},
		],

		presets: [
			[
				'classic',
				{
					docs: {
						sidebarPath: './sidebars.ts',
						// Docs-only site: the overview is the site root, the API reference is /api.
						routeBasePath: '/',
						showLastUpdateTime: true,
						editUrl: `https://github.com/${REPO}/edit/main/docs/`,
					},
					blog: false,
					theme: {
						customCss: './src/css/custom.css',
					},
				} satisfies Preset.Options,
			],
		],

		plugins: [
			// `torcato.dev /` navbar breadcrumb + `← torcato.dev` drawer row. The footer
			// row comes from footerCopyright() below.
			'@rtorcato/shared-docs/docusaurus',
			[
				'@easyops-cn/docusaurus-search-local',
				{
					hashed: true,
					indexDocs: true,
					indexBlog: false,
					docsRouteBasePath: '/',
					highlightSearchTermsOnTargetPage: true,
					searchBarShortcutHint: false,
				},
			],
		],

		themeConfig: {
			image: 'img/social-card.png',
			colorMode: {
				defaultMode: 'dark',
				respectPrefersColorScheme: true,
			},
			// Pre-v1: no Projects dropdown and no Projects footer column. The site stays
			// out of the cross-library nav until it has a v1 release.
			navbar: {
				title: 'py-common',
				logo: {
					alt: 'py-common',
					src: 'img/favicon.svg',
					width: 26,
					height: 26,
				},
				items: [
					{ to: '/', position: 'left', label: 'Docs', activeBaseRegex: '^/py-common/?$' },
					{ to: '/api', position: 'left', label: 'API' },
					{ to: '/changelog', position: 'left', label: 'Changelog' },
					{
						type: 'html',
						position: 'right',
						value: versionChip(version, `${BASE_URL}changelog`),
					},
					{ href: `https://github.com/${REPO}`, label: 'GitHub', position: 'right' },
									],
			},
			footer: {
				style: 'dark',
				links: [
					{
						title: 'Docs',
						items: [
							{ label: 'Installation', to: '/#install' },
							{ label: 'Which package to use', to: '/use-instead' },
							{ label: 'API reference', to: '/api' },
							{ label: 'Changelog', to: '/changelog' },
						],
					},
					{
						title: 'Resources',
						items: [
							{ label: 'GitHub', href: `https://github.com/${REPO}` },
														{ label: 'Roadmap', href: `https://github.com/${REPO}/blob/main/ROADMAP.md` },
						],
					},
					{
						title: 'Community',
						items: [
							{ label: 'rtorcato', href: 'https://github.com/rtorcato' },
							{ label: 'Issues', href: `https://github.com/${REPO}/issues` },
							{ label: 'License (MIT)', href: `https://github.com/${REPO}/blob/main/LICENSE` },
						],
					},
				],
				copyright: footerCopyright(),
			},
			// `theme` is the LIGHT-mode Prism theme and `darkTheme` the dark one; the
			// shared stylesheet assumes this pairing.
			prism: {
				theme: prismThemes.vsLight,
				darkTheme: prismThemes.vsDark,
				additionalLanguages: ['bash', 'python', 'json'],
			},
		} satisfies Preset.ThemeConfig,
	}
}

export default config
