import useDocusaurusContext from '@docusaurus/useDocusaurusContext'
import Pills from '@rtorcato/shared-docs/components/Pills'
import type { ReactElement } from 'react'

/**
 * The intro's meta-pill row. The version comes from `customFields` (the latest
 * git tag, read at build time in docusaurus.config.ts). py-common is vendored
 * from a git tag, not published to npm or PyPI, so the downloads and Node pills
 * are left out.
 */
export default function SitePills(): ReactElement {
	const { siteConfig } = useDocusaurusContext()
	const { version } = siteConfig.customFields as { version: string }
	return <Pills version={version} license="MIT" format="Python ≥ 3.12" deps={0} />
}
