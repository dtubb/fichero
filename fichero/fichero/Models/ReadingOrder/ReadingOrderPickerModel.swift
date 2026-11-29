import SwiftUI

/// The order menu's state, shared by the list's picker (which holds its dialogs and does the work) and a pane head's
/// Pane Options ▸ Order ▸ (`panes.head.one-menu-button`, #6741), so both menus are the same menu.
@MainActor
@Observable
final class ReadingOrderPickerModel {
    /// New Order… / New Flow… asked for, while its name is typed.
    var naming: ReadingOrderChoice.NewKind?
    var name = ""
    /// The pass a "Delete This Order…" asks to delete, while its confirmation shows.
    var confirmingPassDelete: String?
    /// Flows from earlier pages (or the project) this page could continue (#5160 residue).
    var flowsOnto = ReadingOrderChoice.FlowsOnto()
    /// A Continue a Flow Here chosen from a menu; the picker places the segments and clears it.
    var continuing: ReadingOrderChoice.ContinuableFlow?
}
