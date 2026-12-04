// User Story 6.1 offline fallback: identifies a fish on the device with the
// Teachable Machine model in public/model/, when Fishial can't be used (no
// internet, or Fishial is down or out of credits).
//
// The model knows 12 species, named by their fish database slugs. It is less
// accurate than Fishial (about 66% on photos it never trained on) and can give
// a fish name to a photo with no fish in it, so the app labels its answers as
// guesses that can be wrong.

import type * as TensorFlow from "@tensorflow/tfjs";

const MODEL_URL = `${import.meta.env.BASE_URL}model/`;

// Below this, the app says the fish couldn't be identified. On the test photos,
// the model answered 73% of them at this level and was right on 78% of those.
export const OFFLINE_MIN_CONFIDENCE = 0.9;

type LoadedModel = { tf: typeof TensorFlow; model: TensorFlow.LayersModel; labels: string[]; size: number };
let loading: Promise<LoadedModel> | null = null;

// TensorFlow.js is large, so it's only downloaded the first time it's needed.
function loadModel(): Promise<LoadedModel> {
  loading ??= (async () => {
    const tf = await import("@tensorflow/tfjs");
    const [model, metadata] = await Promise.all([
      tf.loadLayersModel(`${MODEL_URL}model.json`),
      fetch(`${MODEL_URL}metadata.json`).then((response) => response.json()),
    ]);
    return { tf, model, labels: metadata.labels, size: metadata.imageSize };
  })();
  loading.catch(() => {
    loading = null; // try again next time
  });
  return loading;
}

// Starts downloading the model in the background when the app opens, so it's
// ready if the user loses internet later while the app is still open.
export function preloadOfflineModel() {
  loadModel().catch(() => {
    // No internet yet: it will be tried again when it's needed.
  });
}

function readImage(photo: string): Promise<HTMLImageElement> {
  return new Promise((resolve, reject) => {
    const image = new Image();
    image.onload = () => resolve(image);
    image.onerror = () => reject(new Error("Could not read the photo."));
    image.src = photo;
  });
}

// Returns the most likely species' slug, or null when the model isn't sure
// enough. Throws if the model can't be loaded.
export async function identifyOffline(photo: string): Promise<{ slug: string; confidence: number } | null> {
  const { tf, model, labels, size } = await loadModel();
  const image = await readImage(photo);

  // The same preparation Teachable Machine used in training: the center square
  // of the photo, shrunk to 224x224, with pixels scaled from -1 to 1.
  const scores = tf.tidy(() => {
    const pixels = tf.browser.fromPixels(image).toFloat();
    const [height, width] = pixels.shape;
    const side = Math.min(height, width);
    const top = (height - side) / 2 / height;
    const left = (width - side) / 2 / width;
    const square = tf.image.cropAndResize(
      pixels.expandDims(0) as TensorFlow.Tensor4D,
      [[top, left, top + side / height, left + side / width]],
      [0],
      [size, size],
    );
    // The photo is checked twice, as taken and mirrored (a fish facing left is
    // the same fish facing right), and the two answers are averaged. On the test
    // photos this gave fewer wrong answers (19 instead of 21) at the same cutoff.
    const both = tf.concat([square, tf.image.flipLeftRight(square)]);
    const [taken, mirrored] = (model.predict(both.div(127.5).sub(1)) as TensorFlow.Tensor).arraySync() as number[][];
    return taken.map((score, i) => (score + mirrored[i]) / 2);
  });

  const best = scores.indexOf(Math.max(...scores));
  if (scores[best] < OFFLINE_MIN_CONFIDENCE) return null;
  return { slug: labels[best], confidence: scores[best] };
}

// "black-sea-bass" -> "Black Sea Bass", for when the fish database can't be reached.
export function nameFromSlug(slug: string): string {
  return slug
    .split("-")
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1))
    .join(" ");
}
