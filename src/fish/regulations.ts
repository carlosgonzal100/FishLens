// Curated NYSDEC 2026 reference data, not a location-specific compliance engine.
export const FRESH_RULES = "https://dec.ny.gov/sites/default/files/2026-03/fishguide26.pdf";
export const MARINE_RULES = "https://dec.ny.gov/things-to-do/saltwater-fishing/recreational-fishing-regulations";
export const LICENSE_SOURCE = "https://dec.ny.gov/regulatory/permits-licenses/sporting-and-use";
export type Rule = { area: string; season: string; size: string; limit: string };
const bass: Rule[] = [{area:"Statewide freshwater, unless special rules apply",season:"June 15–November 30",size:"12 inches minimum",limit:"5 black bass combined daily"},{area:"Statewide freshwater, unless special rules apply",season:"December 1–June 14",size:"Catch and release; artificial lures only",limit:"No harvest"}];
const fresh = (season:string,size:string,limit:string): Rule[] => [{area:"Statewide freshwater, unless special rules apply",season,size,limit}];
const marine = (season:string,size:string,limit:string): Rule[] => [{area:"New York marine waters",season,size,limit}];
const rules: Record<string, Rule[]> = {
  "largemouth-bass":bass,"smallmouth-bass":bass,
  "chain-pickerel":fresh("May 1–March 15","15 inches minimum","5 daily"),
  "walleye":fresh("May 1–March 15","15 inches minimum","5 daily"),
  "yellow-perch":fresh("Year-round","No statewide minimum","50 daily"),
  "bluegill":fresh("Year-round","No statewide minimum","25 sunfish combined daily"),
  "pumpkinseed":fresh("Year-round","No statewide minimum","25 sunfish combined daily"),
  "winter-flounder":marine("April 1–May 30","12 inches minimum","2 possession limit"),
  "weakfish":marine("Year-round","16 inches minimum (whole fish)","1 possession limit"),
  "oyster-toadfish":marine("July 16–May 14","10 inches minimum","3 possession limit"),
  "atlantic-cod":marine("September 1–May 31","23 inches minimum","5 possession limit"),
  "spanish-mackerel":marine("Year-round","14 inches minimum","15 possession limit"),
  "fluke":[...marine("May 4–August 1","19 inches minimum","3 possession limit"),...marine("August 2–October 15","19.5 inches minimum","3 possession limit")],
  "black-sea-bass":[...marine("May 16–August 31","16 inches minimum","3 possession limit"),...marine("September 1–December 31","16 inches minimum","6 possession limit")],
  "striped-bass":[{area:"Marine waters south of George Washington Bridge",season:"April 15–December 15",size:"28–31 inch slot (consult official measurement rules)",limit:"1 possession limit"},{area:"Hudson River north of George Washington Bridge",season:"April 1–November 30",size:"23–28 inch slot (consult official measurement rules)",limit:"1 possession limit"}],
};
export function regulationsFor(slug:string): Rule[] { return Object.prototype.hasOwnProperty.call(rules,slug) ? rules[slug] : []; }
export const licenseInfo = {
 freshwater:{title:"Freshwater fishing",text:"Anglers aged 16 or older generally need a New York freshwater fishing license. Annual, seven-day and one-day licenses are available. Exemptions include anglers under 16 and certain licensed preserves."},
 saltwater:{title:"Saltwater fishing",text:"Anglers aged 16 or older generally need free recreational marine fishing registration when fishing for marine fish or migratory marine fish in applicable waters. Exceptions and additional permits may apply, including federal permits for certain species."},
};
