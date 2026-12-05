// Sends a question to the AI assistant (User Story 6.2) through the Django
// backend, which calls Claude. The API key stays on the server.
//
// User Story 6.3: after identifying a fish, the user can ask about it. Its name
// is sent as `fish`, and the backend checks it before it reaches the prompt.

import { API_URL } from "../auth/accounts";
import { getSessionToken } from "../auth/session";

// The same limit as the backend, which refuses longer questions.
export const MAX_QUESTION_LENGTH = 500;

const SERVER_ERROR = "We can't reach the assistant right now. Please try again.";

export type AssistantReply = { answer: string; source: string } | { error: string };

export async function askAssistant(question: string, fish?: string): Promise<AssistantReply> {
  try {
    const response = await fetch(`${API_URL}/api/chat/ask/`, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Authorization: `Bearer ${getSessionToken()}`,
      },
      body: JSON.stringify(fish ? { question, fish } : { question }),
    });
    const body = await response.json();
    if (response.status === 200) return { answer: body.answer, source: body.source };
    // e.g. "Please sign in again." or "Questions can be at most 500 characters."
    return { error: body.errors?.question ?? body.errors?.fish ?? body.errors?.form ?? SERVER_ERROR };
  } catch {
    return { error: SERVER_ERROR };
  }
}
