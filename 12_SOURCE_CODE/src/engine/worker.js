/* Message interface between the user interface and the session. The same handler runs inside a Web Worker
 * (normal case, the page never blocks) or, if the browser refuses workers, directly in the page. */
(function (root) {
  "use strict";
  const node = typeof module !== "undefined" && module.exports;
  const { Session } = node ? require("./session.js") : root.OptiSession;
  const G = node ? require("./migrate.js") : root.OptiMigrate;

  function createHandler(schema, emit) {
    const s = new Session(schema);
    let shown = 0;
    const progress = (phase, done, total) => { const t = Date.now(); if (t - shown > 80 || done === 0) { shown = t; emit({ phase, done, total }); } };
    const api = {
      configure: (a) => s.configure(a),
      addFile: (a) => s.addFile(a.name, a.bytes, a.opts, progress),
      reprocess: (a) => s.reprocess(a.index, a.opts, progress),
      removeFile: (a) => s.removeFile(a.index),
      headerOf: (a) => s.headerOf(a.index),
      reset: () => s.reset(),
      setRules: (a) => s.setRules(a.rules),
      query: (a) => s.query(a),
      summary: () => s.summary(),
      insights: () => s.insights(),
      edit: (a) => s.edit(a.ids || s.idsOfView(a.query), a.patch),
      undo: () => s.undo(),
      redo: () => s.redo(),
      link: (a) => s.linkWorkbook(a.name, a.bytes),
      unlink: () => s.unlink(),
      plan: () => s.planInfo(),
      takeover: () => s.takeover(progress),
      export: (a) => s.export(a.kind, a.lang, a.decimal),
      migrate: (a) => G.migrate(schema, a.from, a.to),
      inspect: (a) => G.inspect(schema, a.bytes),
    };
    return async (method, args) => {
      if (!Object.prototype.hasOwnProperty.call(api, method)) throw new Error("unknown method");
      return api[method](args || {});
    };
  }

  /* Worker side: messages {id, method, args} -> {id, result} | {id, error: {code, detail}} | {progress} */
  function serve(scope) {
    let handler = null, queue = Promise.resolve();
    scope.onmessage = (e) => {
      const m = e.data;
      if (m.schema) { handler = createHandler(m.schema, (p) => scope.postMessage({ progress: p })); return; }
      queue = queue.then(async () => {
        try {
          const result = await handler(m.method, m.args);
          scope.postMessage({ id: m.id, result }, result && result.bytes instanceof Uint8Array ? [result.bytes.buffer] : []);
        } catch (x) { scope.postMessage({ id: m.id, error: { code: x.code || "unexpected", detail: x.detail || String(x.message || x) } }); }
      });
    };
  }

  const W = { createHandler, serve };
  if (node) module.exports = W;
  else {
    root.OptiWorker = W;
    if (typeof WorkerGlobalScope !== "undefined" && root instanceof WorkerGlobalScope) serve(root);
  }
})(typeof self !== "undefined" ? self : this);
