import SwiftUI

/// A word's variants and who gave each (`source.disagree.popover`); at the top the word as written, cut from the page; each
/// variant a button that makes it the line's reading, and Edit… for a reading no reader gave (#8492,
/// `source.disagree.pick-a-candidate-with-its-origin-and-the-word-as-written`).
struct DisagreementWordPopover: View {
    let word: String
    let rows: [ReadingDisagreement.VariantRow]
    /// Readers with no reading of the line, "<label>: <why>", quiet under the variants.
    var absent: [String] = []
    /// What the agreement is; shown on tapping the ⓘ.
    var definition: String?
    /// Where the word is on the page, or the line to fetch the picture of.
    var crop: DisagreementCrop?
    var pageImage: PlatformImage?
    /// The frame `crop`'s rectangle is measured in (the route's image size).
    var frame: CGSize?
    var loadLinePicture: (String) async -> Data? = { _ in nil }
    /// The chosen text in the word's place, and the readers that gave it (empty: typed).
    var choose: (_ choice: String, _ proposedBy: [String]) -> Void = { _, _ in }

    @State private var showsDefinition = false
    @State private var editing = false
    @State private var typed = ""
    @State private var linePicture: PlatformImage?

    static let cropWidth: CGFloat = 260

    var body: some View {
        VStack(alignment: .leading, spacing: 6) {
            wordAsWritten
            Text(word).font(.headline)
            ForEach(rows.indices, id: \.self) { index in
                let row = rows[index]
                Button {
                    choose(row.choice, row.readerIds)
                } label: {
                    VStack(alignment: .leading, spacing: 2) {
                        HStack(alignment: .firstTextBaseline) {
                            Text(row.text).font(BundledFonts.shared.font(.body))  // a variant is line text (#5842)
                            Spacer()
                            Text(row.count).font(.caption).monospacedDigit().foregroundStyle(.secondary)
                        }
                        Text(row.readers).font(.caption).foregroundStyle(.secondary)
                    }
                    .contentShape(Rectangle())
                }
                .buttonStyle(.plain)
                .keyboardShortcut(index < 9 ? KeyboardShortcut(KeyEquivalent(Character("\(index + 1)")), modifiers: []) : nil)
                .help("Use this reading of the word (\(index + 1))")
                .accessibilityLabel("Use \(row.text), \(row.count), \(row.readers)")
                .accessibilityIdentifier("reader.disagreement.popover.pick.\(index)")
            }
            ForEach(absent, id: \.self) { Text($0).font(.caption).foregroundStyle(.tertiary) }
            Divider()
            if editing {
                TextField("Reading", text: $typed)
                    .font(BundledFonts.shared.font(.body))
                    .onSubmit { submitTyped() }
                    .accessibilityIdentifier("reader.disagreement.popover.editField")
            } else {
                Button(Self.editTitle) { typed = word; editing = true }
                    .accessibilityIdentifier("reader.disagreement.popover.edit")
            }
            if let definition, !definition.isEmpty {
                Button("About this agreement", systemImage: "info.circle") { showsDefinition.toggle() }
                    .labelStyle(.iconOnly)
                    .buttonStyle(.plain)
                    .popover(isPresented: $showsDefinition) {
                        Text(definition).font(.caption).padding().frame(width: 260)
                    }
            }
        }
        .padding()
        .frame(minWidth: 220)
        .accessibilityIdentifier("reader.disagreement.popover")
        .task(id: crop) {
            guard case .line(let segmentId)? = crop else { return }
            linePicture = await loadLinePicture(segmentId).flatMap { PlatformImage(data: $0) }
        }
    }

    static let editTitle = "Edit…"

    /// A typed reading the readers did not give: no proposers.
    func submitTyped() {
        let words = typed.trimmingCharacters(in: .whitespacesAndNewlines)
        guard !words.isEmpty else { return }
        editing = false
        choose(words, [])
    }

    /// The word cut from the page (or the line's picture), zoomed to the popover's width.
    @ViewBuilder
    private var wordAsWritten: some View {
        switch crop {
        case .page(let rect)?:
            if let pageImage, let frame, frame.width > 0, frame.height > 0, rect.width > 0, rect.height > 0 {
                let size = pageImage.size
                let toImage = CGSize(width: size.width / frame.width, height: size.height / frame.height)
                let scale = Self.cropWidth / (rect.width * toImage.width)
                Image(platformImage: pageImage)
                    .resizable()
                    .frame(width: size.width * scale, height: size.height * scale)
                    .offset(x: -rect.minX * toImage.width * scale, y: -rect.minY * toImage.height * scale)
                    .frame(width: Self.cropWidth, height: rect.height * toImage.height * scale, alignment: .topLeading)
                    .clipped()
                    .accessibilityLabel("The word as written")
                    .accessibilityIdentifier("reader.disagreement.popover.crop")
            }
        case .line?:
            if let linePicture {
                Image(platformImage: linePicture)
                    .resizable()
                    .scaledToFit()
                    .frame(maxWidth: Self.cropWidth)
                    .accessibilityLabel("The line as written")
                    .accessibilityIdentifier("reader.disagreement.popover.crop")
            }
        case nil:
            EmptyView()
        }
    }
}

#Preview("A word two runs read one way and two another") {
    let page = DisagreementPreview.page
    let ref = ReadingDisagreement.WordRef(line: 0, word: 2)
    let word = page.word(ref)
    DisagreementWordPopover(
        word: word?.text ?? "casa", rows: word.map { page.variantRows(for: $0, inLine: 0) } ?? [],
        absent: ["Claude Haiku: read the page, not tied to this line"], definition: "Agreement is 1 − d / L.",
        crop: DisagreementCrop.of(page, ref)
    )
}
