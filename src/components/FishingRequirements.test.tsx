import { render, screen, cleanup } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";
import { CatchRegulations, LicenseRequirements } from "./FishingRequirements";
import FishingLicenseScreen from "../screens/FishingLicenseScreen";
import { hasNoDecLimit, regulationsFor } from "../fish/regulations";
import fishList from "../../backend/fish/data/fish_species.json";
afterEach(cleanup);
describe("Fishing requirements",()=>{
 it("shows species-specific freshwater rules",()=>{render(<CatchRegulations fish={{slug:"largemouth-bass",commonName:"Bass",water:"freshwater",picture:null}}/>);expect(screen.getByText(/5 black bass combined daily/)).toBeTruthy();expect(screen.getByText(/No harvest/)).toBeTruthy();});
 it("shows regional marine rules",()=>{render(<CatchRegulations fish={{slug:"striped-bass",commonName:"Striped Bass",water:"saltwater",picture:null}}/>);expect(screen.getByText(/Marine waters south/)).toBeTruthy();expect(screen.getByText(/Hudson River north/)).toBeTruthy();});
 it("does not imply missing rules mean unrestricted fishing",()=>{render(<CatchRegulations fish={{slug:"unknown",commonName:"Unknown",water:"saltwater",picture:null}}/>);expect(screen.getByText(/does not mean/)).toBeTruthy();});
 it("shows activity-specific requirements",()=>{render(<LicenseRequirements water="saltwater"/>);expect(screen.getByText(/free recreational marine/)).toBeTruthy();expect(screen.queryByText(/seven-day/)).toBeNull();});
 it("shows both license categories",()=>{render(<FishingLicenseScreen onBack={()=>{}}/>);expect(screen.getByText(/seven-day/)).toBeTruthy();expect(screen.getByText(/free recreational marine/)).toBeTruthy();});
 it("shows porgy (scup) rules for shore and boat anglers",()=>{render(<CatchRegulations fish={{slug:"porgy",commonName:"Porgy",water:"saltwater",picture:null}}/>);expect(screen.getByText(/9.5 inches minimum from shore; 11 inches minimum from a boat/)).toBeTruthy();expect(screen.getByText(/30 possession limit/)).toBeTruthy();});
 it("shows that a protected fish can't be kept",()=>{render(<CatchRegulations fish={{slug:"atlantic-sturgeon",commonName:"Atlantic Sturgeon",water:"saltwater",picture:null}}/>);expect(screen.getByText(/no possession allowed/)).toBeTruthy();expect(screen.queryByText(/have not been added/)).toBeNull();});
 it("says when DEC lists no limit for a species",()=>{render(<CatchRegulations fish={{slug:"sea-robin",commonName:"Sea Robin",water:"saltwater",picture:null}}/>);expect(screen.getByText(/do not list a specific season/)).toBeTruthy();expect(screen.queryByText(/have not been added/)).toBeNull();});
 it("links freshwater fish to the Long Island (Region 1) rules",()=>{render(<CatchRegulations fish={{slug:"brook-trout",commonName:"Brook Trout",water:"freshwater",picture:null}}/>);expect(screen.getByText(/Region 1\) special freshwater rules/)).toBeTruthy();});
 it("covers every fish in the library",()=>{const missing=fishList.filter(f=>regulationsFor(f.slug).length===0&&!hasNoDecLimit(f.slug)).map(f=>f.slug);expect(missing).toEqual([]);});
});
