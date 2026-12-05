import { DatabaseSync } from "node:sqlite";

/**
 * Local compatibility harness for the narrow DurableObjectStorage surface
 * consumed by DurableObjectEventStore. It is not Cloudflare's runtime.
 */
export class SimulatedDurableObjectStorage {
  constructor(filename) {
    this.db = new DatabaseSync(filename);
    this.db.exec("PRAGMA foreign_keys = ON; PRAGMA busy_timeout = 5000;");
    this.sql = {
      exec: (query, ...bindings) => {
        const trimmed = query.trim();
        if (/^(SELECT|PRAGMA|WITH)\b/i.test(trimmed)) {
          const rows = this.db.prepare(query).all(...bindings);
          return { toArray: () => rows, [Symbol.iterator]: () => rows[Symbol.iterator]() };
        }
        if (bindings.length === 0) {
          this.db.exec(query);
        } else {
          this.db.prepare(query).run(...bindings);
        }
        return { toArray: () => [] };
      }
    };
  }

  transactionSync(callback) {
    this.db.exec("BEGIN IMMEDIATE");
    try {
      const result = callback();
      if (result && typeof result.then === "function") {
        throw new TypeError("transactionSync callback must not return a Promise");
      }
      this.db.exec("COMMIT");
      return result;
    } catch (error) {
      this.db.exec("ROLLBACK");
      throw error;
    }
  }

  close() { this.db.close(); }
}
