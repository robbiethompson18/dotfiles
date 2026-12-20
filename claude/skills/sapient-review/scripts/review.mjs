import { readFile } from "node:fs/promises";
import { homedir } from "node:os";

async function sapient(path, body) {
  const token = await readFile(homedir() + "/.claude/docs/sapient-api-token", "utf8");
  const response = await fetch("https://sapient.school/api/" + path, {
    method: body ? "POST" : "GET",
    headers: { Authorization: "Bearer " + token.trim(), "Content-Type": "application/json" },
    body: body && JSON.stringify(body),
    redirect: "error",
    signal: AbortSignal.timeout(body ? 120_000 : 15_000),
  });
  if (!response.ok) throw new Error("Sapient HTTP " + response.status);
  return response.json();
}

export async function startReview() {
  const queue = (await sapient("review/queue")).filter(
    card => card.kind === "review" && card.format === "quick"
  );
  const cards = new Map();
  const attempts = new Map();

  async function next(count = 5) {
    if (!Number.isInteger(count) || count < 1 || count > 5) throw new Error("Load 1 to 5 cards");
    const batch = await Promise.all(queue.slice(0, count).map(async ({ itemId, questionId, question }, i) => {
      const path = "learning-items/" + encodeURIComponent(itemId);
      const detail = await sapient(path);
      // A single item can have several prompts with different answer keys.
      const key = detail.questions.find(q => q.id === questionId && q.question === question);
      if (!key?.idealAnswer?.trim()) throw new Error("Prompt changed or key missing. Refresh the queue.");
      return { number: cards.size + i + 1, question, key: key.idealAnswer, path, itemId, questionId };
    }));
    queue.splice(0, batch.length);
    for (const card of batch) cards.set(card.number, card);
    return batch.map(({ number, question, key }) => ({ number, question, key }));
  }

  function submit(number, answer) {
    const card = cards.get(number);
    if (!card || typeof answer !== "string" || !answer.trim()) throw new Error("Invalid card or answer");
    if (attempts.has(number)) throw new Error("Already submitted. Check status instead.");
    const entry = { number, state: "pending" };
    attempts.set(number, entry);
    // The server records the attempt before responding. Never retry an ambiguous failure.
    entry.done = sapient(card.path + "/grade", { questionId: card.questionId, answer })
      .then(attempt => {
        if (attempt.learningItemId !== card.itemId || attempt.questionId !== card.questionId ||
            !["again", "hard", "good", "easy"].includes(attempt.grade)) {
          throw new Error("Unexpected grade response");
        }
        entry.state = "recorded";
        entry.grade = attempt.grade;
        entry.feedback = attempt.feedback;
      })
      .catch(error => {
        entry.state = "unconfirmed";
        entry.error = error.message;
      });
    return status();
  }

  function status() {
    return Array.from(attempts.values(), ({ number, state, grade, error }) => ({ number, state, grade, error }));
  }

  async function finish() {
    await Promise.all(Array.from(attempts.values(), entry => entry.done));
    return status();
  }

  return { next, submit, status, finish, feedback: number => attempts.get(number)?.feedback };
}
