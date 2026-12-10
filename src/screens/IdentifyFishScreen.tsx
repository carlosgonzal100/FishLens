import { useRef, useState, type ChangeEvent } from "react";
import Brand from "../components/Brand";
import { identifyFish, shrinkPhoto, type Identification } from "../fish/identifyFish";
import { checkImageFile } from "../profile/profilePicture";
import "./FishLibraryScreen.css";
import "./IdentifyFishScreen.css";

// User Story 6.1 - Identify a Fish Using a Photo. Only signed-in users can see it.
// The user takes a photo with the camera or chooses one from the device, submits
// it, and gets one result. Picking a new photo replaces the old one.
// User Story 6.3: from the result, the user can ask the AI assistant about that fish.
export default function IdentifyFishScreen({
  onBack,
  onOpenFish,
  onAskAbout,
}: {
  onBack: () => void;
  onOpenFish: (slug: string) => void;
  onAskAbout: (fish: string) => void;
}) {
  const cameraInput = useRef<HTMLInputElement>(null);
  const chooseInput = useRef<HTMLInputElement>(null);
  const [photo, setPhoto] = useState<string | null>(null);
  const [photoError, setPhotoError] = useState("");
  const [identifying, setIdentifying] = useState(false);
  const [result, setResult] = useState<Identification | null>(null);

  async function handlePhoto(event: ChangeEvent<HTMLInputElement>) {
    const file = event.target.files?.[0];
    event.target.value = ""; // lets the same photo be picked again
    if (!file) return;

    setResult(null);
    setPhoto(null);
    const problem = checkImageFile(file);
    if (problem) {
      setPhotoError(problem);
      return;
    }
    try {
      setPhoto(await shrinkPhoto(file));
      setPhotoError("");
    } catch {
      setPhotoError("We couldn't read that photo. Please try another one.");
    }
  }

  // AC2: the photo is sent for identification.
  async function handleIdentify() {
    if (!photo) return;
    setIdentifying(true);
    setResult(await identifyFish(photo));
    setIdentifying(false);
  }

  return (
    <main className="library-screen">
      <section className="library-card">
        <header className="library-header">
          <button className="library-back" type="button" onClick={onBack}>
            <span aria-hidden="true">←</span> Dashboard
          </button>
          <Brand />
        </header>

        <div className="library-body">
          <div className="library-title">
            <div className="title-rule" />
            <h1>Identify a Fish</h1>
            <p>Take or choose one photo of a fish, and FishLens will try to name the species.</p>
            <p className="identify-tip">
              Tip: photograph the whole fish from the side, filling most of the picture.
            </p>
          </div>

          {/* AC1: the device camera, or a photo already on the device */}
          <div className="identify-actions">
            <button
              className="identify-button"
              type="button"
              disabled={identifying}
              onClick={() => cameraInput.current?.click()}
            >
              Take photo
            </button>
            <button
              className="identify-button"
              type="button"
              disabled={identifying}
              onClick={() => chooseInput.current?.click()}
            >
              Choose photo
            </button>
            <input
              ref={cameraInput}
              type="file"
              accept="image/*"
              capture="environment"
              aria-label="Take a photo of a fish"
              hidden
              onChange={(event) => void handlePhoto(event)}
            />
            <input
              ref={chooseInput}
              type="file"
              // On some Android phones, Chrome can't read photos from the Android photo
              // picker, which opens when only images are accepted. Listing a PDF too opens
              // the file browser instead, which works. checkImageFile still refuses PDFs.
              accept="image/jpeg,image/png,image/webp,application/pdf"
              aria-label="Choose a photo of a fish"
              hidden
              onChange={(event) => void handlePhoto(event)}
            />
          </div>

          {photoError && <p className="library-error" role="alert">{photoError}</p>}

          {photo && (
            <div className="identify-photo">
              <img src={photo} alt="The photo to identify" />
              <button
                className="identify-button identify-submit"
                type="button"
                disabled={identifying}
                onClick={() => void handleIdentify()}
              >
                {identifying ? "Identifying…" : "Identify fish"}
              </button>
            </div>
          )}

          {result && <IdentificationResult result={result} onOpenFish={onOpenFish} onAskAbout={onAskAbout} />}
        </div>
      </section>
    </main>
  );
}

function IdentificationResult({
  result,
  onOpenFish,
  onAskAbout,
}: {
  result: Identification;
  onOpenFish: (slug: string) => void;
  onAskAbout: (fish: string) => void;
}) {
  // User Story 6.3: opens the AI assistant, already asking about this fish.
  const askButton = (fish: string) => (
    <button className="identify-button" type="button" onClick={() => onAskAbout(fish)}>
      Ask the AI assistant about {fish}
    </button>
  );

  if (result.kind === "error") {
    return <p className="library-error" role="alert">{result.message}</p>;
  }

  if (result.kind === "unavailable") {
    return (
      <p className="identify-result" role="status">
        Fish identification isn't available right now. Please try again later.
      </p>
    );
  }

  // AC4
  if (result.kind === "not-identified") {
    return (
      <p className="identify-result" role="status">
        We couldn't identify this fish. Try a clear photo with the whole fish in view.
      </p>
    );
  }

  // The device's model made a guess because Fishial couldn't be used.
  if (result.kind === "offline-guess") {
    return (
      <div className="identify-result" role="status">
        <p className="identify-label">Offline guess</p>
        <h2>{result.name}</h2>
        <p className="identify-note">
          This guess was made on your device and can be wrong. Connect to the internet for a more accurate
          identification.
        </p>
        {result.linked && (
          <button className="identify-button" type="button" onClick={() => onOpenFish(result.slug)}>
            See {result.name} in the Fish Library
          </button>
        )}
        {askButton(result.name)}
      </div>
    );
  }

  // AC3: the species, linked to its page in the fish library when we have one.
  // Shows the common name (our database's, else Fishial's) and the scientific name.
  const name = result.fish?.commonName ?? result.commonName ?? result.scientificName;
  return (
    <div className="identify-result" role="status">
      <p className="identify-label">This looks like</p>
      <h2>{name}</h2>
      {name !== result.scientificName && <p className="fish-scientific">{result.scientificName}</p>}
      {result.fish ? (
        <button className="identify-button" type="button" onClick={() => onOpenFish(result.fish!.slug)}>
          See {result.fish.commonName} in the Fish Library
        </button>
      ) : (
        <p className="identify-note">This species isn't in the Fish Library yet.</p>
      )}
      {askButton(name)}
    </div>
  );
}
