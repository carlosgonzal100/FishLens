import FishingLicenseScreen from "./screens/FishingLicenseScreen";
import { FollowingTimeline } from "./components/CatchActivity";

import { useEffect, useRef, useState } from "react";
import { clearLoadedAccount, loadSignedInAccount, revokeSession } from "./auth/accounts";
import { endSession, getSessionToken, isSignedIn } from "./auth/session";
import { saveFishLibraryForOffline } from "./fish/fishDatabase";
import { preloadOfflineModel } from "./fish/offlineModel";
import SplashScreen from "./screens/SplashScreen";
import StarterScreen from "./screens/StarterScreen";
import SignInScreen from "./screens/SignInScreen";
import RegisterScreen from "./screens/RegisterScreen";
import DashboardScreen from "./screens/DashboardScreen";
import ProfileScreen from "./screens/ProfileScreen";
import AuthenticationSettings from "./AuthenticationSettings";
import SensitiveAccountScreen from "./screens/SensitiveAccountScreen";
import DeleteAccountScreen from "./screens/DeleteAccountScreen";
import ChatScreen from "./screens/ChatScreen";
import FishLibraryScreen from "./screens/FishLibraryScreen";
import IdentifyFishScreen from "./screens/IdentifyFishScreen";

import FindAnglersScreen from "./screens/FindAnglersScreen";
import AnglerProfileScreen from "./screens/AnglerProfileScreen";

type Screen =
  | "splash"
  | "starter"
  | "sign-in"
  | "register"
  | "dashboard"
  | "profile"
  | "authentication-settings"
  | "sensitive-account"
  | "delete-account"
  | "chat"
  | "fish-library"
  | "identify-fish"
  | "find-anglers"
  | "angler-profile"
  | "following-timeline"
  | "fishing-license";

// Screens that only signed-in users may see.
const PROTECTED_SCREENS: Screen[] = [
  "dashboard",
  "profile",
  "authentication-settings",
  "sensitive-account",
  "delete-account",
  "chat",
  "fish-library",
  "identify-fish",
  "find-anglers",
  "angler-profile",
  "following-timeline",
  "fishing-license",
];

export default function App() {
  const [screen, setScreen] = useState<Screen>("splash");
  // User Story 6.1: the identified fish the library opens to, if any.
  const [libraryFish, setLibraryFish] = useState<string | undefined>();

  // User Stories 3.1 and 3.2: the username of the angler whose profile is open.
  const [anglerUsername, setAnglerUsername] = useState("");
  // User Story 6.3: the identified fish the AI assistant is asked about, if any.
  const [chatFish, setChatFish] = useState<string | undefined>();

  // User Story 6.1 offline fallback: download the fish model while there's
  // internet, so it can still identify fish if the connection drops later.
  useEffect(() => {
    preloadOfflineModel();
  }, []);

  const signingOut = useRef(false);
  const [signOutWarning, setSignOutWarning] = useState("");

  async function handleSignOut() {
    if (signingOut.current || !isSignedIn()) return;
    signingOut.current = true;
    const token = getSessionToken();
    // Clear local access immediately, even if the server is unreachable.
    endSession();
    clearLoadedAccount();
    setSignOutWarning("");
    setScreen("sign-in");
    signingOut.current = false;
    if (token && !(await revokeSession(token)) && !isSignedIn()) {
      setSignOutWarning("Signed out on this device, but server session revocation could not be confirmed. The old session may remain valid until it expires.");
    }
  }

  // When the app opens: show the splash, then go to the dashboard if already
  // signed in (US 1.1), otherwise to the starter screen. A saved token the
  // backend rejects signs the user out. If the backend can't be reached, they
  // stay signed in.
  useEffect(() => {
    if (screen !== "splash") return;
    const timer = window.setTimeout(async () => {
      if (isSignedIn() && (await loadSignedInAccount()) === "rejected") {
        endSession();
      }
      setScreen(isSignedIn() ? "dashboard" : "starter");
    }, 1800);
    return () => window.clearTimeout(timer);
  }, [screen]);

  // US 1.1 / 1.4: signed-out users can't reach protected screens.
  const current: Screen =
    PROTECTED_SCREENS.includes(screen) && !isSignedIn()
      ? "starter"
      : screen;

  // Offline mode: once signed in, save the fish library on the device so it can
  // be read later with no internet. Once each time the app opens.
  const librarySaved = useRef(false);
  useEffect(() => {
    if (current === "dashboard" && !librarySaved.current) {
      librarySaved.current = true;
      void saveFishLibraryForOffline();
    }
  }, [current]);

  switch (current) {
    case "splash":
      return <SplashScreen />;

    case "starter":
      return (
        <StarterScreen
          onSignIn={() => setScreen("sign-in")}
          onRegister={() => setScreen("register")}
        />
      );

    case "sign-in":
      return (
        <>
          {signOutWarning && <p role="alert">{signOutWarning}</p>}
          <SignInScreen
            onBack={() => { setSignOutWarning(""); setScreen("starter"); }}
            onSuccess={() => { setSignOutWarning(""); setScreen("dashboard"); }}
          />
        </>
      );

    case "register":
      return <RegisterScreen onBack={() => setScreen("starter")} />;

    case "dashboard":
      return (
        <DashboardScreen
          onViewProfile={async () => {
            const result = await loadSignedInAccount();
            if (!isSignedIn()) { clearLoadedAccount(); return; }
            if (result === "rejected") {
              endSession();
              setScreen("sign-in");
              return;
            }
            setScreen("profile");
          }}
          onSignOut={handleSignOut}
          onOpenChat={() => { setChatFish(undefined); setScreen("chat"); }}
          onOpenLibrary={() => {
            setLibraryFish(undefined);
            setScreen("fish-library");
          }}
          onIdentifyFish={() => setScreen("identify-fish")}
          onFishingLicense={() => setScreen("fishing-license")}
          onTimeline={() => setScreen("following-timeline")}
          onFindAnglers={() => setScreen("find-anglers")}
        />
      );

    case "fishing-license":
      return <FishingLicenseScreen onBack={() => setScreen("dashboard")} />;

    case "fish-library":
      // User Story 5.1: browse the fish database
      return <FishLibraryScreen key={libraryFish} openSlug={libraryFish} onBack={() => setScreen("dashboard")} />;

    case "identify-fish":
      // User Story 6.1: identify a fish from a photo
      return (
        <IdentifyFishScreen
          onBack={() => setScreen("dashboard")}
          onOpenFish={(slug) => {
            setLibraryFish(slug);
            setScreen("fish-library");
          }}
          onAskAbout={(fish) => {
            // User Story 6.3: ask the AI assistant about the identified fish
            setChatFish(fish);
            setScreen("chat");
          }}
        />
      );

    case "following-timeline":
      return <FollowingTimeline onBack={() => setScreen("dashboard")} />;

    case "find-anglers":
      // User Story 3.1: find other anglers to follow
      return (
        <FindAnglersScreen
          onBack={() => setScreen("dashboard")}
          onOpenAngler={(username) => {
            setAnglerUsername(username);
            setScreen("angler-profile");
          }}
        />
      );

    case "angler-profile":
      // User Stories 3.1 and 3.2: follow, unfollow, or request to follow
      return (
        <AnglerProfileScreen
          key={anglerUsername}
          username={anglerUsername}
          onBack={() => setScreen("find-anglers")}
        />
      );

    case "chat":
      // User Story 6.2: the AI assistant, and 6.3: about an identified fish
      return <ChatScreen key={chatFish ?? ""} fish={chatFish} onBack={() => setScreen("dashboard")} />;

    case "profile":
      return (
        <ProfileScreen
          onBack={() => setScreen("dashboard")}
          onAuthenticationSettings={() => setScreen("authentication-settings")}
          onManageSensitiveAccount={() => setScreen("sensitive-account")}
          onDeleteAccount={() => setScreen("delete-account")}
        />
      );

    case "authentication-settings":
      return <AuthenticationSettings onBack={() => setScreen("profile")} />;

    case "sensitive-account":
      return <SensitiveAccountScreen onBack={() => setScreen("profile")} onPasswordChanged={() => { endSession(); clearLoadedAccount(); setScreen("sign-in"); }} />;
    
    case "delete-account":
       return  <DeleteAccountScreen onBack={() => setScreen("profile")} onDeleted={() => { endSession(); clearLoadedAccount(); setSignOutWarning(""); setScreen("sign-in"); }} />;

    default:
      return <StarterScreen onSignIn={() => setScreen("sign-in")} onRegister={() => setScreen("register")} />;
  }
}
