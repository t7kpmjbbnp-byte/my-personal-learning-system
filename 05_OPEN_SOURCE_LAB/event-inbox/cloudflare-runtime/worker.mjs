import { DurableObject } from "cloudflare:workers";
import { DurableObjectEventStore } from "../durable-object-event-store.mjs";
import { isLoopbackRequest } from "../local-only-boundary.mjs";

/**
 * Local-only runtime wrapper. This is not imported by sync-worker and has no
 * production bindings, secrets, routes, or external service integrations.
 */
export class EventInboxTestObject extends DurableObject {
  constructor(ctx, env) {
    super(ctx, env);
    this.store = new DurableObjectEventStore(ctx.storage);
  }

  async fetch(request) {
    if (!isLoopbackRequest(request)) return Response.json({ error: "local_test_only" }, { status: 403 });
    const url = new URL(request.url);

    if (request.method === "GET" && url.pathname === "/health") {
      // snapshot forces construction/schema initialization before reporting ready.
      this.store.snapshot();
      return Response.json({ ok: true, runtime: "wrangler-local-do" });
    }

    if (request.method === "GET" && url.pathname === "/snapshot") {
      return Response.json(this.store.snapshot());
    }

    if (request.method !== "POST") {
      return Response.json({ error: "method_not_allowed" }, { status: 405 });
    }

    let body;
    try {
      body = await request.json();
    } catch {
      return Response.json({ error: "invalid_json" }, { status: 400 });
    }

    if (url.pathname === "/accept") {
      return Response.json(this.store.acceptVerifiedEvent(
        body.event,
        body.rawBodySha256,
        body.receivedAt
      ));
    }
    if (url.pathname === "/enqueue") {
      return Response.json(this.store.enqueuePending(body.now));
    }
    if (url.pathname === "/claim") {
      try {
        return Response.json(this.store.claimNext(body.workerId, {
          now: body.now,
          leaseMs: body.leaseMs
        }));
      } catch (error) {
        return Response.json({ error: String(error.message || error) }, { status: 400 });
      }
    }
    if (url.pathname === "/mark-review-required") {
      try {
        return Response.json(this.store.markReviewRequired(
          body.taskId,
          body.workerId,
          body.leaseToken,
          body.now
        ));
      } catch (error) {
        return Response.json({ error: String(error.message || error) }, { status: 400 });
      }
    }

    return Response.json({ error: "not_found" }, { status: 404 });
  }
}

export default {
  async fetch(request, env) {
    if (!isLoopbackRequest(request)) return Response.json({ error: "local_test_only" }, { status: 403 });
    const id = env.EVENT_INBOX_TEST.idFromName("local-event-inbox-test");
    return env.EVENT_INBOX_TEST.get(id).fetch(request);
  }
};
