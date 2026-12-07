import { render, screen, cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { CatchRegulations, LicenseRequirements } from "./FishingRequirements";
import FishingLicenseScreen from "../screens/FishingLicenseScreen";
afterEach(cleanup);
describe("Fishing requirements",()=>{
 it("shows species-specific freshwater rules",()=>{render(<CatchRegulations fish={{slug:"largemouth-bass",commonName:"Bass",water:"freshwater",picture:null}}/>);expect(screen.getByText(/5 black bass combined daily/)).toBeTruthy();expect(screen.getByText(/No harvest/)).toBeTruthy();});
 it("shows regional marine rules",()=>{render(<CatchRegulations fish={{slug:"striped-bass",commonName:"Striped Bass",water:"saltwater",picture:null}}/>);expect(screen.getByText(/Marine waters south/)).toBeTruthy();expect(screen.getByText(/Hudson River north/)).toBeTruthy();});
 it("does not imply missing rules mean unrestricted fishing",()=>{render(<CatchRegulations fish={{slug:"unknown",commonName:"Unknown",water:"saltwater",picture:null}}/>);expect(screen.getByText(/does not mean/)).toBeTruthy();});
 it("shows activity-specific requirements",()=>{render(<LicenseRequirements water="saltwater"/>);expect(screen.getByText(/free recreational marine/)).toBeTruthy();expect(screen.queryByText(/seven-day/)).toBeNull();});
 it("shows both license categories",()=>{render(<FishingLicenseScreen onBack={()=>{}}/>);expect(screen.getByText(/seven-day/)).toBeTruthy();expect(screen.getByText(/free recreational marine/)).toBeTruthy();});
});
