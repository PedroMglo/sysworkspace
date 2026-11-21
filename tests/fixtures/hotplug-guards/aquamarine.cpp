void Aquamarine::CDRMBackend::flushAsyncCommitEvents() {
    for (const auto& connector : connectors) {
        if (connector->output && connector->output->asyncCommitEventPending)
            emitAsyncCommitEvent(connector->output);
    }
}
