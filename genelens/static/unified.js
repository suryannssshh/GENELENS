(() => {
  const e = (id) => document.getElementById(id);
  let pair = false,
    report = null;
  let current;
  let want3D = false;
  const tab = Array.from(crypto.getRandomValues(new Uint8Array(16)), (n) =>
    n.toString(16).padStart(2, "0"),
  ).join("");
  function bases(id) {
    const input = e(id).value.trim();
    if (!input.startsWith(">")) return input;
    const lines = input.split(/\r\n?|\n/);
    lines.shift();
    if (lines.some((line) => line.trimStart().startsWith(">")))
      throw Error("Use one FASTA record per sequence.");
    return lines.join("").trim();
  }
  function clearInputs() {
    clearRun();
    for (const id of ["dna-a", "dna-b", "file-a", "file-b"]) e(id).value = "";
  }
  e("clear").onclick = () => {
    clearInputs();
    e("dna-a").focus();
  };
  function clearRun(resetConsent = true) {
    current?.abort();
    current = undefined;
    report = null;
    want3D = false;
    e("structure-hint").replaceChildren();
    if (resetConsent) e("consent").checked = false;
    e("output").hidden = true;
    e("comparison").replaceChildren();
    e("profiles").replaceChildren();
    e("analyze").disabled = false;
    e("status").textContent = "";
  }
  for (const id of ["dna-a", "dna-b"]) e(id).oninput = () => clearRun();
  e("consent").onchange = () => clearRun(false);
  window.addEventListener("pagehide", clearInputs);
  function sleep(ms, signal) {
    signal.throwIfAborted();
    return new Promise((resolve, reject) => {
      const timer = setTimeout(() => {
        signal.removeEventListener("abort", stop);
        resolve();
      }, ms);
      function stop() {
        clearTimeout(timer);
        reject(signal.reason);
      }
      signal.addEventListener("abort", stop, { once: true });
    });
  }
  async function req(signal, url, payload) {
    signal.throwIfAborted();
    const options = payload
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(payload),
        }
      : {};
    const r = await fetch(url, {
      ...options,
      headers: { ...options.headers, "X-GeneLens-Tab": tab },
      signal,
      redirect: "error",
      cache: "no-store",
    });
    const d = await r.json();
    if (!r.ok)
      throw Error(typeof d.detail === "string" ? d.detail : "Request failed");
    return d;
  }
  function node(tag, text, parent) {
    const n = document.createElement(tag);
    n.textContent = text;
    if (parent) parent.append(n);
    return n;
  }
  function panel(parent, title) {
    const n = node("article", "", parent);
    n.className = "panel";
    node("h3", title, n);
    return n;
  }
  // Every "no 3D view" outcome names its own reason. A failed search is never
  // reported as "no match".
  function notice(parent, title, text) {
    const n = node("div", "", parent);
    n.className = "notice";
    node("strong", title, n);
    node("p", text, n);
    return n;
  }
  function show3D() {
    const target = document.querySelector("#profiles .structure-panel");
    if (!target) return;
    target.scrollIntoView({ block: "start" });
    target.focus({ preventScroll: true });
  }
  function hint3D(title, text, focusId) {
    e("structure-hint").replaceChildren();
    notice(e("structure-hint"), title, text);
    e(focusId).focus({ preventScroll: true });
    e("structure-hint").scrollIntoView({ block: "center" });
  }
  e("view-3d").onclick = () => {
    e("structure-hint").replaceChildren();
    const empty = ["dna-a", ...(pair ? ["dna-b"] : [])].find(
      (id) => !e(id).value.trim(),
    );
    if (empty)
      return hint3D(
        "Add a DNA sequence first",
        "Paste a sequence or choose “Try public ubiquitin example”, then select View 3D structure again.",
        empty,
      );
    if (!e("consent").checked)
      return hint3D(
        "Permission needed to search for a 3D structure",
        "Tick the “Allow external” box above, then select View 3D structure again. The box clears whenever the sequence changes, so tick it last.",
        "consent",
      );
    if (report) return show3D();
    want3D = true;
    if (!e("analyze").disabled) e("analyze").click();
  };
  function mode(v) {
    if (pair !== v) clearRun();
    pair = v;
    e("second").hidden = !v;
    e("single").classList.toggle("selected", !v);
    e("pair").classList.toggle("selected", v);
  }
  e("example").onclick = () => {
    clearInputs();
    const protein =
      "MQIFVKTLTGKTITLEVEPSDTIENVKAKIQDKEGIPPDQQRLIFAGKQLEDGRTLSDYNIQKESTLHLVLRLRGG";
    const codons = Object.fromEntries(
      Array.from("ACDEFGHIKLMNPQRSTVWY").map((a, i) => [
        a,
        "GCT TGT GAT GAA TTT GGT CAT ATT AAA CTG ATG AAT CCT CAA CGT TCT ACT GTT TGG TAT".split(
          " ",
        )[i],
      ]),
    );
    const dna = Array.from(protein, (a) => codons[a]).join("") + "TAA";
    e("dna-a").value = dna;
    e("dna-b").value = dna.slice(0, -6) + "GCTTAA";
    e("status").textContent =
      "Public example loaded: synthetic DNA encoding ubiquitin. To see its 3D structure, tick the “Allow external” box, then select View 3D structure.";
  };
  e("single").onclick = () => mode(false);
  e("pair").onclick = () => mode(true);
  for (const id of ["a", "b"])
    e("file-" + id).onchange = async () => {
      const f = e("file-" + id).files[0];
      if (!f) return;
      clearRun();
      e("dna-" + id).value = "";
      if (f.size <= 20000) {
        const read = (current = new AbortController());
        e("analyze").disabled = true;
        try {
          const text = await f.text();
          if (!read.signal.aborted) e("dna-" + id).value = text;
        } catch {
          if (!read.signal.aborted)
            e("status").textContent = "Unable to read this file.";
        } finally {
          if (!read.signal.aborted) e("analyze").disabled = false;
        }
      } else e("status").textContent = "File must be under 20 KB.";
    };
  async function blast(signal, p, out) {
    const status = node("p", "Submitting sequence to NCBI…", out);
    try {
      const d = await req(signal, "/api/blast", {
        sequence: p.dna.sequence,
        consent: true,
      });
      for (let i = 0; i < 15; i++) {
        await sleep(65000, signal);
        const r = await req(signal, "/api/blast/" + d.rid);
        if (r.status === "WAITING") {
          status.textContent = "NCBI search running…";
          continue;
        }
        if (r.status !== "READY") throw Error(r.status);
        p.blast = r;
        status.textContent = r.hits.length
          ? "Sequence similarity matches (not confirmed identity)"
          : "No hits";
        for (const h of r.hits) {
          const a = node("a", h.accession + " · " + h.description, out);
          a.href =
            "https://www.ncbi.nlm.nih.gov/nuccore/" +
            encodeURIComponent(h.accession);
          a.target = "_blank";
          a.rel = "noopener";
          node(
            "p",
            "Identity " +
              h.identity +
              "% · HSP coverage " +
              h.coverage +
              "% · E-value " +
              h.evalue,
            out,
          );
        }
        const match = r.hits.find(
          (h) =>
            h.identity === 100 &&
            h.coverage === 100 &&
            h.query_start === 1 &&
            h.query_end === p.dna.length &&
            h.subject_end - h.subject_start + 1 === p.dna.length &&
            /NC_[0-9]+\.[0-9]+/.test(h.hit_id || h.accession),
        );
        const v = panel(out, "Reference-linked variant evidence");
        if (match) {
          try {
            const accession = (match.hit_id || match.accession).match(
              /NC_[0-9]+\.[0-9]+/,
            )[0];
            const result = await req(signal, "/api/linked-variants", {
              sequence: p.dna.sequence,
              accession,
              start: match.subject_start,
              consent: true,
            });
            p.variants = result;
            node("p", result.note, v);
            for (const x of result.results) {
              const a = node("a", x.hgvs + " · " + x.significance, v);
              a.href = x.url;
              a.target = "_blank";
              a.rel = "noopener";
              node("p", "", v);
            }
          } catch (err) {
            node("p", err.message, v);
          }
        } else
          node(
            "p",
            "No exact forward genomic RefSeq interval identified; no clinical assertions assigned.",
            v,
          );
        return;
      }
      throw Error("Search still pending");
    } catch (err) {
      status.textContent = "BLAST: " + err.message;
      p.blast_error = err.message;
    }
  }
  let viewerPromise;
  function loadViewer() {
    if (!viewerPromise)
      viewerPromise = new Promise((resolve, reject) => {
        const tag = document.createElement("script");
        tag.src = "/static/3dmol-3.0.0.min.js";
        tag.integrity =
          "sha384-im1q6KeE/I9CzisqKyDaaKEOraUbZkj2RCRtmq8lpMuZJTjPhLB1xXd8ZzMhxX3R";
        tag.onload = () => resolve(window.$3Dmol || window["3Dmol"]);
        tag.onerror = () => {
          viewerPromise = null;
          reject(Error("Verified viewer unavailable"));
        };
        document.head.append(tag);
      });
    return viewerPromise;
  }
  async function coordinates(id, signal) {
    const response = await fetch(
      "https://files.rcsb.org/download/" + id + ".cif",
      {
        signal,
        redirect: "error",
        credentials: "omit",
        referrerPolicy: "no-referrer",
      },
    );
    if (!response.ok || !response.body) throw Error("Coordinates unavailable");
    const reader = response.body.getReader();
    const decoder = new TextDecoder();
    let size = 0,
      data = "";
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        size += value.byteLength;
        if (size > 12000000) {
          await reader.cancel();
          throw Error("Reference too large for the beta viewer");
        }
        data += decoder.decode(value, { stream: true });
      }
    } finally {
      reader.releaseLock();
    }
    data += decoder.decode();
    if (data.trimStart().split(/\s+/, 1)[0].toUpperCase() !== "DATA_" + id)
      throw Error("Coordinate identifier mismatch");
    return data;
  }
  async function showMatches(signal, p, out) {
    const status = node("p", "Searching experimental PDB structures…", out);
    const stage = node("div", "", out);
    let matched;
    try {
      const d = await req(signal, "/api/structure-matches", {
        sequence: p.dna.sequence,
        consent: true,
      });
      if (d.sequence_id !== p.sequence_id || d.protein !== p.protein)
        throw Error("Sequence mismatch");
      p.structure_matches = d;
      matched = d.results[0];
      status.textContent = matched ? d.note : "";
      for (const h of d.results) {
        const a = node("a", h.pdb_id + " · " + h.name, out);
        a.href = h.url;
        a.target = "_blank";
        a.rel = "noopener";
        node(
          "p",
          h.organisms.join(", ") +
            " · " +
            h.methods.join(", ") +
            " · " +
            (h.resolution.join(", ") || "Not reported") +
            " Å",
          out,
        );
        node(
          "p",
          "Sequence identity: " +
            (h.alignment.sequence_identity == null
              ? "Not reported"
              : (100 * h.alignment.sequence_identity).toFixed(1) + "%") +
            " · E-value: " +
            (h.alignment.evalue ?? "Not reported"),
          out,
        );
      }
      if (!d.results.length) {
        notice(
          out,
          "No matching 3D structure found",
          "The Protein Data Bank returned no experimental structure similar enough to this candidate protein. Many proteins have never had their structure solved. GeneLens does not show an unrelated structure instead.",
        );
        return;
      }
      const h = d.results[0];
      node("h4", "3D reference · " + h.pdb_id, stage);
      signal.throwIfAborted();
      if (!/^[0-9A-Z]{4}$/.test(h.pdb_id) || !h.chains?.length)
        throw Error("No verified reference chain");
      const [viewer, cif] = await Promise.all([
        loadViewer(),
        coordinates(h.pdb_id, signal),
      ]);
      signal.throwIfAborted();
      if (!viewer?.createViewer) throw Error("Reference viewer unavailable");
      const target = node("div", "", stage);
      target.style.cssText = "height:360px;position:relative";
      const v = viewer.createViewer(target, { backgroundColor: "#10282c" });
      signal.addEventListener("abort", () => v.clear(), { once: true });
      const model = v.addModel(cif, "cif");
      if (!model.selectedAtoms({ chain: h.chains, atom: "CA" }).length) {
        target.remove();
        throw Error("No coordinates for the matched protein chain");
      }
      v.setStyle({}, {});
      v.setStyle({ chain: h.chains }, { cartoon: { color: "spectrum" } });
      v.zoomTo({ chain: h.chains });
      v.render();
      const controls = node("div", "", stage);
      controls.className = "actions";
      for (const [label, style] of [
        ["Cartoon", { cartoon: { color: "spectrum" } }],
        ["Sticks", { stick: {} }],
      ]) {
        const btn = node("button", label, controls);
        btn.className = "outline";
        btn.onclick = () => {
          v.setStyle({}, {});
          v.setStyle({ chain: h.chains }, style);
          v.render();
        };
      }
      const reset = node("button", "Reset view", controls);
      reset.className = "outline";
      reset.onclick = () => {
        v.zoomTo({ chain: h.chains });
        v.render();
      };
    } catch (err) {
      if (signal.aborted) return;
      if (matched)
        notice(
          stage,
          "Match found, but the 3D view could not load",
          err.message +
            ". Open " +
            matched.pdb_id +
            " with the link below to see it on the RCSB website.",
        );
      else {
        status.textContent = "";
        notice(
          out,
          "3D structure search could not be completed",
          err.message.replace(/\.?$/, ".") +
            " This does not mean that no structure exists. Please try again in a minute.",
        );
      }
    }
  }
  function metrics(parent, items) {
    const grid = node("div", "", parent);
    grid.className = "stats";
    for (const [label, value] of items) {
      const card = node("div", "", grid);
      card.className = "stat";
      node("div", label, card).className = "stat-label";
      node("div", String(value), card).className = "stat-value";
    }
  }
  function mapORFs(p, box) {
    const d = p.dna;
    node("h4", "Coding region map", box);
    for (const strand of ["+", "-"]) {
      const lane = node("div", "", box);
      lane.className = "orf-lane";
      node("span", strand + " strand", lane).className = "small";
      const track = node("div", "", lane);
      track.className = "orf-track";
      for (const o of d.orfs.filter((x) => x.strand === strand).slice(0, 12)) {
        const bar = node("button", "", track);
        bar.className = "orf-segment";
        bar.style.left = (100 * (o.start - 1)) / d.length + "%";
        bar.style.width = (100 * (o.end - o.start + 1)) / d.length + "%";
        bar.title = o.start + "–" + o.end + " · " + o.amino_acids + " aa";
        bar.onclick = () => {
          info.textContent =
            bar.title + " · frame " + o.frame + " · " + o.protein;
        };
      }
    }
    const info = node(
      "p",
      "Select a coding region to inspect its translation.",
      box,
    );
    info.className = "small";
  }
  function alignmentView(a, p) {
    metrics(p, [
      ["IDENTITY", a.identity_percent + "%"],
      ["SUBSTITUTIONS", a.counts.substitution],
      ["INSERTED BASES", a.counts.insertion],
      ["DELETED BASES", a.counts.deletion],
    ]);
    const track = node("div", "", p);
    track.className = "mutation-track";
    for (const x of a.changes) {
      const m = node("span", "", track);
      m.className = "mutation " + x.type;
      m.style.left =
        (100 * (x.alignment_column - 1)) / a.alignment_length + "%";
      m.title = x.type + " at alignment column " + x.alignment_column;
    }
    node(
      "p",
      "Mutation map · red substitution · amber insertion · purple deletion",
      p,
    ).className = "small";
    const view = node("div", "", p);
    view.className = "alignment-view";
    for (let i = 0; i < a.reference.length; i += 60) {
      for (const [label, s] of [
        ["A", a.reference],
        ["B", a.query],
      ]) {
        const line = node("div", label + "  ", view);
        for (let j = i; j < Math.min(i + 60, s.length); j++) {
          const n = node("span", s[j], line);
          if (a.reference[j] !== a.query[j]) n.className = "changed";
        }
      }
    }
    const table = node("table", "", p);
    const head = node("tr", "", table);
    for (const h of ["Type", "A position", "B position", "Change"])
      node("th", h, head);
    for (const x of a.changes.slice(0, 200)) {
      const row = node("tr", "", table);
      for (const v of [
        x.type,
        x.reference_position,
        x.query_position,
        x.reference + " → " + x.query,
      ])
        node("td", String(v), row);
    }
    if (a.changes.length > 200)
      node("p", "First 200 changes shown; full report available in JSON.", p);
    node("p", a.method, p).className = "small";
  }
  function render(p, parent, i) {
    const box = panel(parent, "Sequence " + (i ? "B" : "A"));
    const d = p.dna;
    metrics(box, [
      ["BASES", d.length],
      ["GC", d.gc_percent === null ? "N/A" : d.gc_percent + "%"],
      ["ORFs", d.orfs.length],
      ["PROTEIN AA", p.protein.length],
    ]);
    const composition = node("div", "", box);
    for (const [base, count] of Object.entries(d.counts)) {
      const row = node("div", "", composition);
      row.className = "bar-row";
      node("span", base, row);
      const bg = node("div", "", row);
      bg.className = "bar-bg";
      const bar = node("div", "", bg);
      bar.className = "bar base-" + base;
      bar.style.width = (100 * count) / d.length + "%";
      node("span", String(count), row);
    }
    mapORFs(p, box);
    node("p", p.note, box);
    if (p.candidate) {
      node("h4", "Candidate encoded protein", box);
      node(
        "p",
        p.candidate.strand +
          " strand · bases " +
          p.candidate.start +
          "–" +
          p.candidate.end +
          " · " +
          p.protein.length +
          " residues",
        box,
      );
      node("pre", p.protein, box);
    } else node("p", "No complete unambiguous candidate ORF found.", box);
    const details = node("details", "", box);
    node("summary", "DNA and six-frame translations", details);
    node("pre", d.sequence, details);
    for (const [k, v] of Object.entries(d.frames))
      node("pre", k + ": " + v, details);
    const f = panel(box, "3D structure · closest experimental match");
    f.classList.add("structure-panel");
    f.tabIndex = -1;
    const b = panel(box, "Sequence identification");
    return { b, f };
  }
  e("analyze").onclick = async () => {
    const jump = want3D;
    clearRun(false);
    current = new AbortController();
    const { signal } = current;
    const button = e("analyze");
    button.disabled = true;
    e("output").hidden = true;
    report = null;
    e("status").textContent = "Analyzing…";
    const consent = e("consent").checked;
    try {
      const result = await req(signal, "/api/workspace", {
        sequence: bases("dna-a"),
        other: pair ? bases("dna-b") : null,
      });
      signal.throwIfAborted();
      report = result;
      e("output").hidden = false;
      const c = e("comparison");
      c.replaceChildren();
      if (report.alignment) {
        const a = report.alignment;
        const p = panel(
          c,
          "DNA comparison · " + a.identity_percent + "% identity",
        );
        alignmentView(a, p);
        const x = report.profiles[0].protein,
          y = report.profiles[1].protein;
        node(
          "p",
          x && y
            ? x === y
              ? "Candidate proteins identical"
              : "Candidate proteins differ; coding context not confirmed."
            : "Protein comparison unavailable.",
          p,
        );
      }
      const out = e("profiles");
      out.replaceChildren();
      out.className = pair ? "result-grid" : "";
      const panels = report.profiles.map((p, i) => render(p, out, i));
      e("status").textContent = consent
        ? "Server analysis complete. external research running"
        : "Server analysis complete";
      if (jump || want3D) show3D();
      const tasks = [];
      for (let i = 0; i < panels.length; i++) {
        const p = result.profiles[i],
          v = panels[i];
        if (consent && p.dna.length >= 30 && !p.dna.ambiguous_count) {
          tasks.push(
            (async () => {
              if (i) await sleep(11000, signal);
              await blast(signal, p, v.b);
            })(),
          );
        } else
          node(
            "p",
            "External search not requested or sequence unsuitable.",
            v.b,
          );
      }
      tasks.push(
        (async () => {
          for (let i = 0; i < panels.length; i++) {
            const p = result.profiles[i],
              v = panels[i];
            if (consent && p.protein.length >= 25)
              await showMatches(signal, p, v.f);
            else
              notice(
                v.f,
                p.protein.length >= 25
                  ? "3D structure not searched yet"
                  : "No 3D structure available for this sequence",
                p.protein.length >= 25
                  ? "Tick the “Allow external” box, then select View 3D structure."
                  : p.protein
                    ? "The longest candidate protein has only " +
                      p.protein.length +
                      " amino acids. At least 25 are needed for a reliable structure search."
                    : "No complete protein-coding region was found, so there is no protein to match.",
              );
          }
        })(),
      );
      await Promise.all(tasks);
      signal.throwIfAborted();
      e("status").textContent =
        "Research run finished; see individual results.";
    } catch (err) {
      if (!signal.aborted) e("status").textContent = err.message;
    } finally {
      if (!signal.aborted) {
        button.disabled = false;
        want3D = false;
      }
    }
  };
  e("export").onclick = () => {
    if (!report) return;
    const u = URL.createObjectURL(
      new Blob([JSON.stringify(report, null, 2)], { type: "application/json" }),
    );
    const a = document.createElement("a");
    a.href = u;
    a.download = "genelens-report.json";
    a.click();
    setTimeout(() => URL.revokeObjectURL(u), 1000);
  };
})();
