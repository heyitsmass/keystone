// Serves the keystone OpenCode installer from keystone.heyitsmass.dev so the
// one-liner doesn't need a GitHub URL.
//
//   /                 usage text
//   /install          install.sh from main
//   /install/<ref>    install.sh from a branch, tag or commit (and installs that ref)
//   /tarball/<ref>    the repo tarball install.sh downloads
//
// install.sh is rewritten on the way out so its tarball downloads also come
// from this host and, for /install/<ref>, default to that ref.

const REPO = "heyitsmass/keystone";
const RAW = `https://raw.githubusercontent.com/${REPO}`;
const TARBALL = `https://codeload.github.com/${REPO}/tar.gz`;
const REF_RE = /^[A-Za-z0-9._\-\/]{1,100}$/;
const SHA_RE = /^[0-9a-f]{40}$/;

function validRef(ref) {
  return REF_RE.test(ref) && !ref.includes("..") && !ref.startsWith("/") && !ref.endsWith("/");
}

// Commits never change; branches and tags may move, so cache them briefly.
function ttl(ref) {
  return SHA_RE.test(ref) ? 86400 : 300;
}

function text(body, status = 200) {
  return new Response(body, {
    status,
    headers: { "content-type": "text/plain; charset=utf-8", "cache-control": "public, max-age=300" },
  });
}

async function installer(origin, ref, pinned) {
  const upstream = await fetch(`${RAW}/${ref}/install.sh`, { cf: { cacheTtl: ttl(ref), cacheEverything: true } });
  if (!upstream.ok) return text(`echo "keystone: no installer for ref '${ref}' (${upstream.status})" >&2; exit 1\n`, 404);
  let script = await upstream.text();
  script = script.replace(
    '${KEYSTONE_TARBALL_BASE:-https://codeload.github.com/$repo/tar.gz}',
    `\${KEYSTONE_TARBALL_BASE:-${origin}/tarball}`,
  );
  if (pinned) script = script.replace('${KEYSTONE_REF:-main}', `\${KEYSTONE_REF:-${ref}}`);
  return new Response(script, {
    headers: {
      "content-type": "text/x-shellscript; charset=utf-8",
      "cache-control": `public, max-age=${ttl(ref)}`,
    },
  });
}

async function tarball(ref) {
  const upstream = await fetch(`${TARBALL}/${ref}`, { cf: { cacheTtl: ttl(ref), cacheEverything: true } });
  if (!upstream.ok) return text(`no tarball for ref '${ref}' (${upstream.status})\n`, 404);
  return new Response(upstream.body, {
    headers: {
      "content-type": "application/gzip",
      "content-disposition": `attachment; filename="keystone-${ref.replaceAll("/", "-")}.tar.gz"`,
      "cache-control": `public, max-age=${ttl(ref)}`,
    },
  });
}

function usage(origin) {
  return `keystone: engineering-judgment skills for coding agents (https://github.com/${REPO})

Install into OpenCode (Linux, macOS; needs python3 >= 3.10):
  curl -fsSL ${origin}/install | bash
One project only:
  curl -fsSL ${origin}/install | bash -s -- --project ~/my-app
Remove:
  curl -fsSL ${origin}/install | bash -s -- --uninstall
A specific branch, tag or commit:
  curl -fsSL ${origin}/install/<ref> | bash

Claude Code:
  /plugin marketplace add ${REPO}
  /plugin install keystone@keystone-marketplace
`;
}

export default {
  async fetch(request) {
    if (request.method !== "GET" && request.method !== "HEAD") return text("method not allowed\n", 405);
    const url = new URL(request.url);
    const path = url.pathname.replace(/\/+$/, "") || "/";

    if (path === "/") return text(usage(url.origin));
    if (path === "/install" || path === "/install.sh") return installer(url.origin, "main", false);

    for (const [prefix, handler] of [
      ["/install/", (ref) => installer(url.origin, ref, true)],
      ["/tarball/", (ref) => tarball(ref)],
    ]) {
      if (path.startsWith(prefix)) {
        const ref = decodeURIComponent(path.slice(prefix.length));
        return validRef(ref) ? handler(ref) : text("bad ref\n", 400);
      }
    }
    return text("not found; see /\n", 404);
  },
};
