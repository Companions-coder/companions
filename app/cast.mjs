export class Cast {
  #lead;
  #selected;
  #variants = new Map();

  get selected() {
    return this.#selected;
  }

  select(key) {
    this.#selected = key;
  }

  lineup(work, { model, workerModels, limit }) {
    const available = work.filter(item => item.busy || item.recent);
    if (!available.some(item => item.key === this.#lead)) {
      this.#lead = (available.find(item => item.busy && !item.parent) ||
        available.find(item => item.busy) || available.find(item => !item.parent) || available[0])?.key;
    }
    const selected = available.find(item => item.key === this.#selected);
    if (!selected) this.#selected = undefined;
    const featured = selected || available.find(item => item.key === this.#lead);
    const allowed = new Set(workerModels.filter(id => id !== model));
    const others = available.filter(item => item.key !== featured?.key)
      .sort((a, b) => Number(b.waiting) - Number(a.waiting))
      .slice(0, Math.min(limit - 1, allowed.size));

    const cast = [{ slot: "lead", model, session: featured }];
    for (const session of others) {
      const previous = this.#variants.get(session.key);
      cast.push({ slot: session.key, model: allowed.delete(previous) ? previous : null, session });
    }
    for (const entry of cast.slice(1)) {
      if (!entry.model) {
        entry.model = allowed.values().next().value;
        allowed.delete(entry.model);
      }
      this.#variants.set(entry.slot, entry.model);
    }
    const keys = new Set(work.map(item => item.key));
    for (const key of this.#variants.keys()) if (!keys.has(key)) this.#variants.delete(key);
    return cast;
  }
}
