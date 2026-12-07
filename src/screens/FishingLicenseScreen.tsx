import Brand from "../components/Brand";
import { LicenseRequirements } from "../components/FishingRequirements";
import "./FishLibraryScreen.css";
export default function FishingLicenseScreen({onBack}:{onBack:()=>void}) {
  return <main className="library-screen"><section className="library-card"><header className="library-header"><button className="library-back" type="button" onClick={onBack}>← Dashboard</button><Brand /></header><div className="library-body"><article className="fish-info"><h1>NY Fishing License Requirements</h1><p>Choose the requirements for your fishing activity. Check official exemptions and current rules before fishing.</p><LicenseRequirements water="freshwater"/><LicenseRequirements water="saltwater"/></article></div></section></main>;
}
