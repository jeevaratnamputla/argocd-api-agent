((window) => {
  const ResourceDump = (props) => {
    const safeStringify = (value) => {
      try {
        return JSON.stringify(value, null, 2);
      } catch (_) {
        return String(value);
      }
    };

    const application = props && props.application;
    const resource = props && props.resource;
    const tree = props && props.tree;
    const manifest =
      (resource && resource.manifest) ||
      (resource && resource.liveState) ||
      (resource && resource.targetState) ||
      null;

    return React.createElement(
      "div",
      { style: { padding: "12px", fontFamily: "monospace", whiteSpace: "pre-wrap" } },
      "APPLICATION:\n",
      safeStringify(application),
      "\n\nRESOURCE:\n",
      safeStringify(resource),
      "\n\nMANIFEST:\n",
      safeStringify(manifest),
      "\n\nTREE:\n",
      safeStringify(tree)
    );
  };

  window.extensionsAPI.registerResourceExtension(
    ResourceDump,
    "**",
    "*",
    "Resource Info"
  );
})(window);
