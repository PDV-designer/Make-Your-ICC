const path = require('path');
require('dotenv').config();
const { checkPackageVersions, readRootVersion } = require('../scripts/lib/version.cjs');

// The version lives in the root package.json. Fail the build when this
// package.json disagrees; "npm run version:sync" at the root fixes it.
const versionProblems = checkPackageVersions(readRootVersion(), [
	{ file: 'desktop/package.json', version: require('./package.json').version },
]);
if (versionProblems.length > 0) {
	throw new Error(versionProblems.join('\n'));
}

module.exports = {
	productName: 'Make-Your-ICC',
	executableName: 'make-your-icc',
	appId: 'com.makeyouricc.app',
	artifactName: 'Make-Your-ICC-${version}-${os}-${arch}.${ext}',
	files: [
		'js/**/*',
		'css/**/*',
		'fonts/**/*',
		'main.js',
		'preload.js',
		'server.js',
		'upstream-import/**/*',
		'index.html',
		'web_viewer.zip',
		'local_viewer.zip'
	],
	publish: [
		{
			provider: 'github',
			owner: 'PDV-designer',
			repo: 'Make-Your-ICC',
			releaseType: "release"
		}
	],
	nsis: {
		oneClick: false,
		allowToChangeInstallationDirectory: true,
		perMachine: true,
		runAfterFinish: false
	},
	win: {
		icon: 'assets/icons/icon.ico',
		verifyUpdateCodeSignature: true,
		target: [
			{
				target: 'nsis',
				arch: [
					'x64'
				]
			}
		]
	},
	directories: {
		buildResources: 'assets'
	},
	linux: {
		category: 'Utility',
		target: [
			{
				target: 'AppImage',
				arch: [
					'x64'
				]
			},
			{
				target: 'tar.gz',
				arch: [
					'x64'
				]
			}
		],
		icon: 'assets/icons/icon.png'
	},
	mac: {
		icon: 'assets/icons/icon.icns'
	},
	icon: 'assets/icons/icon.png'
};