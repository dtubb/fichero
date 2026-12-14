import FicheroAPIClient
import Foundation

extension DocumentKGPaneRoute {
    static let globalKGDocumentID = "__kg_global__"

    /// The KG page loads over the custom `fichero-server://engine` origin, NOT a
    /// raw `https://…:8765` URL. `EngineWebViewSchemeHandler` intercepts every
    /// navigation + relative subresource and fetches it through the transport-
    /// agnostic `FicheroClient`, so the whole page works over `.https`, `.uds`,
    /// and in-memory transports alike (a raw engine URL fails `-1004` over UDS
    /// because WKWebView can only dial an HTTP host).
    static var baseURL: String {
        "\(EngineWebViewURL.scheme)://\(EngineWebViewURL.host)"
    }

    /// `pageIds` narrows the assembled transcript to those child pages
    /// (`?pages=id1,id2`) — the multi-page SELECTION rides the same renderer
    /// (Daniel, 2026-08-25: "we already have the WebKit renderer — it's just
    /// telling it what to render"). `representation` flips the SAME page to
    /// another reading of the same scope (`?representation=translation`,
    /// Daniel 2026-08-29): nil means the live content.
    static func documentURL(
        documentId: String, pageIds: [String] = [], representation: String? = nil
    ) -> URL? {
        guard let encoded = documentId.addingPercentEncoding(withAllowedCharacters: .urlPathAllowed) else {
            return nil
        }
        var query: [String] = []
        if !pageIds.isEmpty {
            // A filter that cannot encode must FAIL the URL, never silently
            // widen a two-page selection back to the whole document.
            guard let encodedPages = pageIds.joined(separator: ",")
                .addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) else {
                return nil
            }
            query.append("pages=\(encodedPages)")
        }
        if let representation, !representation.isEmpty {
            // The ARTIFACT view rides the representation channel as
            // "artifact:<id>" (Daniel, 2026-08-30) — one string threads the
            // existing plumbing and load-identity keys, decoded ONLY here.
            if representation.hasPrefix("artifact:") {
                let artifactRef = String(representation.dropFirst("artifact:".count))
                guard !artifactRef.isEmpty,
                      let encodedArtifact = artifactRef
                        .addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) else {
                    return nil
                }
                query.append("artifact_id=\(encodedArtifact)")
            } else if representation.hasPrefix("compare:") {
                // The COMPARE view rides the same channel as
                // "compare:<artifact_type>" (Daniel, 2026-08-30 ruling 6:
                // outputs side by side with a labeled diff) — decoded ONLY
                // here into ?representation=compare&compare_types=<type>.
                let typeRef = String(representation.dropFirst("compare:".count))
                guard !typeRef.isEmpty,
                      let encodedTypes = typeRef
                        .addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) else {
                    return nil
                }
                query.append("representation=compare")
                query.append("compare_types=\(encodedTypes)")
            } else {
                // Same fail-closed rule: a representation that cannot encode
                // must not silently fall back to the live content.
                guard let encodedRepresentation = representation
                    .addingPercentEncoding(withAllowedCharacters: .urlQueryAllowed) else {
                    return nil
                }
                query.append("representation=\(encodedRepresentation)")
            }
        }
        let suffix = query.isEmpty ? "" : "?\(query.joined(separator: "&"))"
        return URL(string: "\(baseURL)/view/document/\(encoded)\(suffix)")
    }

    /// The `FicheroClient` whose transport the KG page's scheme handler funnels
    /// through: the open library rooted at `libraryPath`, and nothing else. Its
    /// `currentLibraryPath` is already set to `libraryPath`, so `requestData`
    /// applies the correct library scoping automatically.
    ///
    /// The Global-library fallback that used to close this function was the
    /// only wrong-scope risk here (#4461). The path match already covers the
    /// global library — it is an open library like any other — so the fallback
    /// could only ever fire when `libraryPath` named NO open library: a stale
    /// path, or a library closed out from under the pane. In that case it
    /// served the global library's knowledge graph for a document that is not
    /// in it, which reads as a real but wrong answer. Returning nil instead
    /// leaves the scheme handler unregistered, and the pane shows its own
    /// load-failure page — an honest failure rather than another library's data.
    @MainActor
    static func webViewClient(libraryPath: String, libraryManager: LibraryManager) -> FicheroClient? {
        libraryManager.library(atPath: libraryPath)?.ficheroClient
    }

    /// No availability gate (2026-07-27, approved): the pane once refused
    /// remote hosts via `supportsAuthenticatedWebView()` on cert-pinning
    /// grounds, but every load now funnels through
    /// `EngineWebViewSchemeHandler` → `FicheroClient.requestData`, whose
    /// middleware applies auth AND SPKI pinning itself (#4066 coverage:
    /// EngineWebViewSchemeHandlerRoutingTests / EngineWebViewRoutingTests
    /// prove UDS + in-memory routing). The gate had become a dead switch
    /// that only blanked the KG pane over remote/UDS transports.
    static func request(
        documentId: String, libraryPath: String,
        pageIds: [String] = [], representation: String? = nil
    ) -> URLRequest? {
        let url: URL?
        if documentId == globalKGDocumentID {
            url = URL(string: "\(baseURL)/view/kg/global")
        } else {
            url = documentURL(documentId: documentId, pageIds: pageIds, representation: representation)
        }
        guard let url else { return nil }
        // No auth headers here: `EngineWebViewSchemeHandler` re-issues every load
        // through `FicheroClient.requestData`, whose middleware stack applies the
        // auth token + `X-Fichero-Library-Path`. Headers set on this request are
        // not forwarded by the handler.
        _ = libraryPath
        return URLRequest(url: url)
    }

    /// Honest failure page for a navigation that actually FAILED (network
    /// drop, engine down) — shown by the coordinators' didFail handlers.
    /// This replaces the retired remote-host "unavailable" copy: the pane
    /// is never gated any more, so the only thing this page may claim is
    /// that a load failed, with the engine's own error detail.
    static func loadFailureHTML(detail: String, retryURL: URL? = nil) -> String {
        let escaped = detail
            .replacingOccurrences(of: "&", with: "&amp;")
            .replacingOccurrences(of: "<", with: "&lt;")
            .replacingOccurrences(of: ">", with: "&gt;")
        // A Retry link back to the same engine URL (#6450); without one, the old sentence.
        let retryLink = retryURL.map { "<p><a href=\"\($0.absoluteString.replacingOccurrences(of: "&", with: "&amp;"))\">Retry</a></p>" }
            ?? "<p>Check that Fichero Server is running, then reopen this pane to retry.</p>"
        return """
        <!doctype html>
        <html lang="en">
        <head>
          <meta charset="utf-8">
          <meta name="viewport" content="width=device-width, initial-scale=1">
          <style>
            /* Semantic palette matching document_view.html so this fallback page
               reads as the same app in light AND dark (#3683), even though the
               theme-injection script doesn't run on this standalone HTML. */
            :root { --bg: #f7f4ee; --text: #1f1d1a; --muted: #6a6258; }
            @media (prefers-color-scheme: dark) {
              :root { --bg: #1e1b18; --text: #ece7df; --muted: #a59b8d; }
            }
            body {
              font-family: -apple-system, BlinkMacSystemFont, "SF Pro Text", system-ui, sans-serif;
              margin: 0; background: var(--bg); color: var(--text);
            }
            main { max-width: 34rem; margin: 0 auto; padding: 2rem 1.25rem; }
            h1 { font-size: 1.1rem; margin: 0 0 0.75rem; }
            p { line-height: 1.45; color: var(--muted); margin: 0.5rem 0; }
          </style>
        </head>
        <body>
          <main>
            <h1>The knowledge graph page failed to load.</h1>
            <p>\(escaped)</p>
            \(retryLink)
          </main>
        </body>
        </html>
        """
    }

    static func bootstrapScript(token: String?, libraryPath: String) -> String {
        let tokenLiteral = jsStringLiteral(token ?? "")
        let libraryLiteral = jsStringLiteral(libraryPath)
        return """
        (function() {
            var nativeToken = '\(tokenLiteral)';
            var nativeTokenSentinel = '__fichero_native_token__';
            window.ficheroToken = nativeTokenSentinel;
            window.ficheroLibrary = '\(libraryLiteral)';
            if (window.ficheroNativeFetchInstalled) { return; }
            window.ficheroNativeFetchInstalled = true;
            var nativeFetch = window.fetch.bind(window);
            window.fetch = function(input, init) {
                var requestURL = typeof input === 'string' ? input : input?.url;
                var url = new URL(requestURL || '', window.location.href);
                var nextInit = init ? Object.assign({}, init) : {};
                var headers = new Headers(nextInit.headers || (input && input.headers) || {});
                if (url.origin === window.location.origin
                    && headers.get('Authorization') === 'Bearer ' + nativeTokenSentinel) {
                    headers.set('Authorization', 'Bearer ' + nativeToken);
                    nextInit.headers = headers;
                }
                return nativeFetch(input, nextInit);
            };
            try {
                Object.defineProperty(window, 'fetch', {
                    value: window.fetch,
                    writable: false,
                    configurable: false
                });
            } catch (sealError) {
                // Older WebKit that rejects redefining fetch: the override still
                // applies, it just stays re-wrappable. Non-fatal.
            }
        })();
        """
    }

    /// Asks the open Reader page to re-read its entities and claims and redraw in place (#1857).
    static let refreshKnowledgeScript = "window.fichero?.refreshKnowledge?.();"

    static func shouldRefreshBootstrapScript(
        hasCachedScript: Bool,
        cachedLibraryPath: String?,
        libraryPath: String,
        force: Bool
    ) -> Bool {
        force || !hasCachedScript || cachedLibraryPath != libraryPath
    }
}
