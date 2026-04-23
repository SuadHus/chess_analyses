export type SSEHandler = (event: string, data: any) => void;

export function subscribeToJob(jobId: string, onEvent: SSEHandler): () => void {
  const es = new EventSource(`/api/analyze/${jobId}/stream`);
  const handler = (name: string) => (ev: MessageEvent) => {
    let data: unknown = ev.data;
    try {
      data = JSON.parse(ev.data);
    } catch {
      /* keep raw */
    }
    onEvent(name, data);
  };
  for (const name of [
    "start",
    "move_progress",
    "move_done",
    "complete",
    "error",
    "ping",
  ]) {
    es.addEventListener(name, handler(name));
  }
  es.onerror = () => {
    onEvent("error", { message: "connection lost" });
    es.close();
  };
  return () => es.close();
}
