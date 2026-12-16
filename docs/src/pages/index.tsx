import Link from '@docusaurus/Link'
import useBaseUrl from '@docusaurus/useBaseUrl'
import useDocusaurusContext from '@docusaurus/useDocusaurusContext'
import CodeBlock from '@theme/CodeBlock'
import FeatureGrid, { FeatureCard } from '@rtorcato/shared-docs/components/FeatureGrid'
import Layout from '@theme/Layout'
import ThemedImage from '@theme/ThemedImage'
import clsx from 'clsx'
import { type KeyboardEvent, type ReactElement, useRef, useState } from 'react'
import styles from './index.module.css'

const TAGLINE = 'Python helpers for building CLIs and AI media tools quicker.'

const EXAMPLES = [
	{
		pkg: 'text',
		code: `from py_common.text import slugify, truncate

# "episode-12-cafe-the-final-cut"
slugify("Épisode 12: Café — the “final” cut!")

# "A very long…"
truncate("A very long title", 12)`,
	},
	{
		pkg: 'timecode',
		code: `from py_common.timecode import format_timestamp, parse_timestamp

# "01:02:03,456", ready for an .srt file
format_timestamp(3723.456)

# 3723.456
parse_timestamp("01:02:03,456")`,
	},
	{
		pkg: 'files',
		code: `from py_common.files import atomic_write_text

# all of the new file, or the old one untouched
atomic_write_text("notes.txt", "Hello\\n")`,
	},
]

const PACKAGES = [
	{
		name: 'text',
		desc: 'Slugs, shortened titles, masking and plurals.',
		fns: ['slugify', 'truncate', 'mask', 'plural'],
	},
	{
		name: 'timecode',
		desc: 'Subtitle timestamps, both ways.',
		fns: ['format_timestamp', 'parse_timestamp', 'format_elapsed'],
	},
	{
		name: 'files',
		desc: 'Writes that never leave half a file.',
		fns: ['atomic_write_text', 'atomic_write_bytes', 'atomic_path'],
	},
	{
		name: 'media',
		desc: 'Duration, size and audio format from ffprobe.',
		fns: ['probe', 'parse_probe'],
	},
	{
		name: 'proc',
		desc: 'Run a command-line tool and fail with one clear error.',
		fns: ['run', 'need'],
	},
	{
		name: 'htmljson',
		desc: 'JSON that is safe inside a script tag.',
		fns: ['script_json'],
	},
	{
		name: 'dirs',
		desc: 'The per-user cache folder, by the XDG rules.',
		fns: ['cache_dir'],
	},
]

function CodeCard(): ReactElement {
	const [active, setActive] = useState(0)
	const tabs = useRef<(HTMLButtonElement | null)[]>([])
	// Arrow keys move between tabs (WAI-ARIA tabs pattern, automatic activation).
	function onKeyDown(e: KeyboardEvent) {
		const last = EXAMPLES.length - 1
		const next = {
			ArrowRight: active === last ? 0 : active + 1,
			ArrowLeft: active === 0 ? last : active - 1,
			Home: 0,
			End: last,
		}[e.key]
		if (next === undefined) return
		e.preventDefault()
		setActive(next)
		tabs.current[next]?.focus()
	}
	return (
		<div className={styles.codeCard}>
			<div
				className={styles.codeTabs}
				role="tablist"
				aria-label="Example module"
				onKeyDown={onKeyDown}
			>
				{EXAMPLES.map((ex, i) => (
					<button
						key={ex.pkg}
						ref={(el) => {
							tabs.current[i] = el
						}}
						type="button"
						role="tab"
						id={`hero-tab-${ex.pkg}`}
						aria-selected={i === active}
						aria-controls="hero-tabpanel"
						tabIndex={i === active ? 0 : -1}
						className={clsx(styles.codeTab, i === active && styles.codeTabActive)}
						onClick={() => setActive(i)}
					>
						{ex.pkg}
					</button>
				))}
			</div>
			<div
				id="hero-tabpanel"
				role="tabpanel"
				aria-labelledby={`hero-tab-${EXAMPLES[active].pkg}`}
				className={styles.codePanel}
			>
				<CodeBlock language="python">{EXAMPLES[active].code}</CodeBlock>
			</div>
		</div>
	)
}

function Hero(): ReactElement {
	const { version } = useDocusaurusContext().siteConfig.customFields as { version: string }
	const mark = { light: useBaseUrl('/img/logo.svg'), dark: useBaseUrl('/img/logo-dark.svg') }
	return (
		<header className={styles.hero}>
			<div className={styles.heroGlow} aria-hidden />
			<div className={styles.heroInner}>
				{/* Decorative: the wordmark below carries the name. */}
				<div className={styles.heroMarkWrap}>
					<ThemedImage className={styles.heroMark} alt="" sources={mark} />
				</div>
				<h1 className={styles.wordmark}>
					py<span className={styles.wmDash}>-</span>
					<span className={styles.wmCommon}>common</span>
				</h1>
				<p className={styles.tagline}>{TAGLINE}</p>
				<p className={styles.heroSub}>One file per module. Standard library only.</p>
				<CodeCard />
				<div className={styles.heroButtons}>
					<Link className={clsx('button button--primary button--lg', styles.cta)} to="/docs">
						Get started →
					</Link>
					<Link className={clsx('button button--lg', styles.ctaSecondary)} to="/api">
						Browse the API
					</Link>
				</div>
				<p className={styles.status}>
					v{version}, Python 3.12 or later. Not on PyPI: you copy in the files you need. The API can
					change until 1.0:{' '}
					<Link to="https://github.com/rtorcato/py-common/blob/main/ROADMAP.md">
						see the roadmap
					</Link>
				</p>
			</div>
		</header>
	)
}

export default function Home(): ReactElement {
	return (
		<Layout title="py-common" description={TAGLINE}>
			<main>
				<Hero />
				<section className={styles.section} aria-label="Why py-common">
					<FeatureGrid>
						<FeatureCard icon="package" title="One file per module">
							Copy <code>text.py</code> on its own. Nothing imports another py-common module, so a
							single file is all you take.
						</FeatureCard>
						<FeatureCard icon="layers" title="Standard library only">
							No dependencies and nothing to install, which is the point. Python 3.12 or later.
						</FeatureCard>
						<FeatureCard icon="shield" title="Checked copies">
							A manifest lists the sha256 of every module, and a script fails your CI when a
							vendored copy has changed.
						</FeatureCard>
						<FeatureCard icon="check" title="Typed and tested">
							Fully typed, <code>mypy --strict</code> clean, and tested on the oldest and newest
							supported Python.
						</FeatureCard>
					</FeatureGrid>
				</section>
				<section className={styles.section}>
					<div className={styles.sectionHead}>
						<h2 className={styles.h2}>Modules</h2>
						<Link className={styles.viewAll} to="/api">
							View full API →
						</Link>
					</div>
					<div className={styles.pkgGrid}>
						{PACKAGES.map((p) => (
							<Link key={p.name} to={`/api/${p.name}`} className={styles.card}>
								<h3 className={styles.cardName}>{p.name}</h3>
								<p className={styles.cardDesc}>{p.desc}</p>
								<div className={styles.chips}>
									{p.fns.map((f) => (
										<code key={f} className={styles.chip}>
											{f}
										</code>
									))}
								</div>
							</Link>
						))}
						<Link to="/use-instead" className={styles.card}>
							<h3 className={styles.cardTitle}>Not sure you need it?</h3>
							<p className={styles.cardDesc}>
								What to reach for first, and when a helper here is better.
							</p>
						</Link>
					</div>
				</section>
			</main>
		</Layout>
	)
}
