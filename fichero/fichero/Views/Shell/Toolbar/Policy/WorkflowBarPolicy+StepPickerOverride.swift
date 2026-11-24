extension WorkflowBarPolicy {
    /// The PICKER reaches a staged PRESET too (Daniel, 2026-09-02: "I tried
    /// detect regions with apple local, but it seems to auto select
    /// google"). `implicitRunOverride` is deliberately tool-steps-only — a
    /// multi-node workflow must not have every node dragged onto one model —
    /// but a preset run as the SINGLE staged step is the toolbar's verb plus
    /// the picker's model, and ignoring the picker made choosing a model a
    /// silent no-op.
    ///
    /// It sends the tier THIS preset resolves to, not the vision tier
    /// (Daniel, 2026-09-04: "I think a lot of it is routing to Apple
    /// Intelligence" — and, in the other direction, a Paleographer Review
    /// that ran on gemini-flash-lite under a claude-opus-5 chip). The gate
    /// used to be `requiresVision || selectionPrefersVision`, so a preset
    /// doing TEXT work sent nothing at all: the engine then resolved the
    /// preset's own embedded model, or the app's stored defaults, and the
    /// user's explicit pick reached neither. Whichever tier the sentence
    /// NAMES for this step is the one the run carries — display and
    /// execution answer to `defaultChoice`, one function.
    ///
    /// It reaches EVERY staged step, not only a lone one (Daniel,
    /// 2026-09-05). This was restricted to a single step to protect each
    /// preset's deliberately-cheap internal nodes from being dragged onto an
    /// expensive tier. That caution cost more than it saved: on a five-step
    /// chain over 90 images, with the bar reading `claude-sonnet-latest`,
    /// "Extract entities" ran on Apple Intelligence and failed. Twelve
    /// shipped preset nodes carry `provider_name: "$small"` — a SIZE-CLASS
    /// alias — and with no choice on the request those nodes resolve $small
    /// against the app's defaults, which seed to Apple. The step picked its
    /// own model, which is precisely what Daniel ruled against: every step
    /// runs the model the bar names, never one of its own from a size class.
    ///
    /// The cost worry was real but is the wrong trade. A user who picks a
    /// model has said what they mean to spend, and a run that silently
    /// substitutes a CHEAPER model is the same defect as one that silently
    /// substitutes a dearer one — both make the sentence a lie. Per-step
    /// capability still holds: the choice resolves through `defaultChoice`,
    /// so a vision step takes the vision tier and a text step the text tier,
    /// and the 2026-09-01 rule ("never claim apple-vision will Translate")
    /// is untouched.
    ///
    /// The engine refuses loudly when a workflow's nodes cannot take an
    /// override (#3804), so an unsuitable send SURFACES instead of silently
    /// running the preset's embedded model.
    static func workflowStepPickerOverride(
        for step: StagedWorkflowStep,
        // Kept in the signature although the rule no longer branches on it:
        // every call site already knows the chain length, and a later rule
        // that needs it (a cost ceiling, say) should not have to re-thread it.
        stagedCount: Int = 1,
        tools: [ToolInfo] = [],
        textTier: WorkflowBarModelChoice? = nil,
        visionTier: WorkflowBarModelChoice?,
        selectionPrefersVision: Bool
    ) -> WorkflowBarModelChoice? {
        guard !step.hasModelOverride,
              case .workflow(let item) = step.kind,
              // The item SAYS whether it takes overrides (false = pinned by
              // design; nil = unknown, engine enforces — fail open, #3804).
              item.acceptsModelOverride != false
        else { return nil }
        let choice = defaultChoice(
            for: step,
            tools: tools,
            textTier: textTier,
            visionTier: visionTier,
            selectionPrefersVision: selectionPrefersVision
        )
        guard let choice, !choice.model.isEmpty else { return nil }
        return choice
    }
}
