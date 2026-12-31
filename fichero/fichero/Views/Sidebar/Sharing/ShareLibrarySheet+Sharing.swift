import FicheroAPIClient
import SwiftUI

extension ShareLibrarySheet {
    @MainActor
    func share() async {
        guard canShare else { return }
        isSharing = true
        shareError = nil
        didShare = false
        pairingCode = nil
        defer { isSharing = false }
        if let folder {
            await shareFolder(folder)
            return
        }
        do {
            // Grant the role — the sheet's actual purpose. We deliberately IGNORE
            // the returned share_url: it is a loopback API URL that 401s and is
            // dead to anyone but this Mac (#3813). The link the recipient opens is
            // the pairing payload built in `pairingLink`.
            _ = try await library.actionsService.shareLibrary(user: personChoice, role: role)
            didShare = true
            // Share by sharing it: if this Mac can host but sharing isn't on yet,
            // turn it on as PART of this one action — mint the cert, start hosting —
            // so the recipient gets a working link without a separate trip to Settings
            // (#3811/#3776). No-op when hosting is already on or this Mac can't host
            // (remote engine / iOS), where the honest fallback card renders instead.
            if !hostingEnabled && canHostFromHere {
                await enableHostingForShare()
                await readSharingState()  // the link goes out once: name the address that works now, not the one read at open (review P1)
            }
            loadSPKIPin()
            await mintPairingCodeIfPossible()
            await loadMembers()
        } catch {
            showFailure(error, "Couldn't share the project")
        }
    }

    /// One folder, not the project: the engine grants the role on that folder to a person who has an account, at once, and says no
    /// in words to anything it cannot do (the person already has the whole project, the folder is not in it).
    @MainActor
    func shareFolder(_ folder: FolderShareTarget) async {
        guard let username = usersStore.users.first(where: { $0.id == personChoice })?.username else {
            shareError = "Choose a person who has an account."
            return
        }
        do {
            try await PairingService(apiRoot: EngineConfig.host).shareFolder(
                username: username, role: role, library: library.url.path, folderId: folder.folderId)
            didFolderShare = true
            await loadMembers()
        } catch {
            showFailure(error, "Couldn't share the folder")
        }
    }

    /// A failure as the one alert: the engine's own words where it gave them (`SharingFailurePrompt.make(sharing:)`); a share only
    /// the owner may make offers Sign In as Owner, and the sheet stays open with its choices for the second try.
    func showFailure(_ error: Error, _ title: String) {
        let ownerSignIn = appState?.ownerSignIn
        failurePrompt = SharingFailurePrompt.make(
            sharing: error, title: title, offers: ownerSignIn == nil ? [] : [.signInAsOwner],
            perform: { _ in Task { await ownerSignIn?.run() } }, copy: { PlatformPasteboard.writeString($0) })
    }

    /// Whether this Mac can prepare its own hosting for the share link: the host
    /// services are in scope AND this is the machine that runs the library's engine.
    var canHostFromHere: Bool {
        backendService != nil && appState != nil && libraryManager != nil && EngineConfig.engineIsLocal
    }

    /// Turn on hosting as part of "Share", mirroring `ShareSettingsView.applySharing`
    /// (the ONE pairing surface) so there is a single behaviour, not a divergent one:
    /// derive the address, restart the engine with TLS to mint the certificate, then
    /// load the pin AFTER the health handshake (the #3811 ordering fix).
    /// ponytail: this mirrors applySharing; the durable home is a shared
    /// enable-hosting primitive both call — extract when the engine lane exposes one.
    @MainActor
    func enableHostingForShare() async {
        guard let backendService, let appState, let libraryManager else { return }
        hostingEnabled = true
        bonjourEnabled = true
        if publicBaseURL.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty {
            publicBaseURL = Self.autoLocalBaseURL
        }

        if backendService.isUsingExternalBackend {
            await appState.checkBackendHealth()
            appState.reconfigureGeneratedClientsForCurrentHost()
            libraryManager.reconfigureGeneratedClientsForCurrentHost()
            return
        }

        do {
            guard let engineRestart else { throw EngineHostSwitchError.restartUnavailable }
            try await engineRestart("Sharing was turned on from the Share sheet") {}
        } catch {
            showFailure(error, "Couldn't turn Sharing on")
        }
    }

    /// Forwards to the single definition in `RemoteAccessConfig` so this sheet and
    /// `ShareSettingsView` cannot derive different addresses (#5042).
    static var autoLocalBaseURL: String { RemoteAccessConfig.autoLocalBaseURL }

    func loadSPKIPin() {
        spkiPin = RemoteAccessConfig.hostedBackendSPKIPin(hostString: publicBaseURL) ?? ""
    }

    /// Mint the short-lived, single-use pair code — same code semantics as the QR.
    /// Skipped when there is no reachable address to bind it to; the honest
    /// unavailable state renders instead of a dead link.
    @MainActor
    func mintPairingCodeIfPossible() async {
        guard shareLinkUnavailableReason == nil else { return }
        // With accounts the link is the project's and the way to reach this Mac, no code: the person signs in with the
        // username and password they were told (`sharing.people.sign-in-without-a-code`, Step 8.9).
        if Self.sharesWithPeople(multiuser: EngineConfig.multiuserEnabled, folder: folder != nil) {
            pairingCode = PairingCodeRecord(code: "", expiresAt: nil)
            return
        }
        do {
            pairingCode = try await PairingService(apiRoot: EngineConfig.host)
                .createPairingCode(library: library.url.path, also: alsoLibraries)
        } catch {
            showFailure(error, "Couldn't make the link")
        }
    }

    /// The one link format (#3774/#3813): reachable host + SPKI pin + pair code,
    /// as the `fichero://` payload iOS's `PairingQRCodePayloadDecoder` already
    /// parses. Identical to the QR and the copyable pairing link — not a second
    /// format, and never the loopback share_url.
    /// The rows the engine's state allows; the sharing address alone when the state is not loaded.
    var addressRows: [AddressRow] {
        AddressChoiceModel.rows(
            sharingAddress: publicBaseURL, tailnetURL: sharingState?.tailnetURL, tailnetForward: sharingState?.tailnetForward,
            lanIP: sharingState?.lanIP)
    }

    var pairingLink: String? {
        guard let pairingCode,
              // The saved address is the fallback only when there are no rows at all; rows that are all greyed mean no link,
              // never a link to the address the engine said cannot work.
              let reachableURL = AddressChoiceModel.root(for: addressChoice, rows: addressRows)
                ?? (addressRows.isEmpty ? (try? validatedHostedRemoteURL(from: publicBaseURL)) : nil)
        else { return nil }
        guard let payload = PairingLinkAddresses.payload(
            chosen: reachableURL, rows: addressRows, code: pairingCode, spkiPin: spkiPin, libraryPath: library.url.path)
        else { return nil }
        return try? RemoteClientPairing.inviteLinkString(from: payload)
    }

    /// An engine started on a local socket with no TCP+TLS listener (`sharing.share.says-why-no-link`, #9434): said at once,
    /// with the setting, instead of a link that never comes. The same words serve a remote connection over Tailscale.
    static func noNetworkListenerReason(_ state: SharingStateRecord?, hostingEnabled: Bool) -> (headline: String, detail: String)? {
        // With Sharing off the app's own engine has no listener by design: "Sharing is off" says it, and Share turns it on.
        guard hostingEnabled, state?.networkListener == false else { return nil }
        return ("This engine was started without network sharing",
                "It listens on a local socket only. Restart it with FICHERO_TCP_TLS_ALSO=1 (and FICHERO_TLS_CERTFILE and "
                + "FICHERO_TLS_KEYFILE set) so it can make a link.")
    }

    /// Why there is no working share link yet — honest, named, and pointing at the
    /// fix. Mirrors the pairing surface's `PairingBlocker` vocabulary without
    /// coupling this cross-platform sheet to that AppKit-only type.
    var shareLinkUnavailableReason: (headline: String, detail: String)? {
        guard EngineConfig.engineIsLocal else {
            return ("This project is hosted on another machine",
                    "Sharing happens on the Mac that hosts the project, not on this one.")
        }
        guard hostingEnabled else {
            return ("Sharing is off",
                    "Turn sharing on so Fichero can prepare a reachable address and a security code for the link.")
        }
        if let noListener = Self.noNetworkListenerReason(sharingState, hostingEnabled: hostingEnabled) { return noListener }
        do {
            _ = try validatedHostedRemoteURL(from: publicBaseURL)
        } catch {
            return ("No reachable address yet",
                    "This Mac only has a loopback address that other devices can't open. "
                    + "Turning sharing on derives a shareable address.")
        }
        // A publicly-trusted address needs no certificate of ours, so it is
        // never "still minting" — only an engine serving its own cert can be.
        let reachableURL = try? validatedHostedRemoteURL(from: publicBaseURL)
        guard let reachableURL,
              RemoteClientPairing.invitePin(spkiPin, for: reachableURL) != .missing else {
            return ("Preparing the security certificate",
                    "Fichero is still minting the certificate for this address — try again in a moment.")
        }
        return nil
    }

    /// An honest note about what the working link actually reaches (#5042).
    ///
    /// A `.local` address is mDNS: it works on the same local network and nowhere
    /// else, and plenty of managed networks — university campuses especially —
    /// do not resolve it at all, so the link looks valid and is dead.
    ///
    /// This is deliberately NOT part of `shareLinkUnavailableReason`, which means
    /// "cannot proceed". The link is genuinely valid on a LAN, so it is still
    /// offered; we just say what its reach is and where to widen it.
    var localNetworkOnlyAdvisory: String? {
        // The address the link carries, not the sharing address: a `.local` sharer's link may name its `.ts.net` row (review Q1).
        let linked = AddressChoiceModel.root(for: addressChoice, rows: addressRows)?.absoluteString ?? publicBaseURL
        guard RemoteAccessConfig.isLocalNetworkOnly(linked) else { return nil }
        return "This address only works on the same local network, and some networks "
            + "(many campus and office ones) can't reach it at all. To connect from "
            + "anywhere, set a Tailscale address in Settings → Sharing → Advanced."
    }

    var sharedPersonName: String {
        usersStore.users.first(where: { $0.id == personChoice }).map { displayName($0) } ?? "this person"
    }

    func copyPairingLink() {
        guard let pairingLink else { return }
        PlatformPasteboard.writeString(pairingLink)
        copied = true
        Task {
            try? await Task.sleep(for: .seconds(2))
            copied = false
        }
    }
}
