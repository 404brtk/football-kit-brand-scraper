from bs4 import BeautifulSoup
import requests
import re
import csv

BASE_URL = "https://www.footballkitarchive.com"

LEAGUES = [
    "premier-league", "la-liga", "serie-a", "bundesliga", "ligue-1",
    "primeira-liga", "eredivisie", "super-lig", "saudi-pro-league",
    "ekstraklasa", "euro"
]

HEADERS = {
    'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
}

# fetch soup
def get_soup(url):
    try:
        response = requests.get(url, headers=HEADERS, timeout=10)
        response.raise_for_status()
        return BeautifulSoup(response.text, 'html.parser')
    except requests.exceptions.RequestException as e:
        print(f"Error fetching {url}: {e}")
        return None

# extract all teams urls from league page
def get_teams_urls(league):
    url = f"{BASE_URL}/{league}-kits/"
    soup = get_soup(url)
    if not soup:
        return []
    
    team_links = soup.select("div.team-list a")
    teams = [(link.get_text(strip=True), BASE_URL + link['href']) for link in team_links]
    return teams

# extract kits for a team from team page, with year extraction and sorting
def get_sorted_kits(soup):
    if not soup:
        return []
    
    kits = []
    kit_containers = soup.select("div.collection-kits div.kit-container")
    # if no kit-container, fallback to single kit
    if not kit_containers:
        kit_containers = [soup]

    for container in kit_containers:
        kit_divs = container.select("div.kit")
        for kit_div in kit_divs:
            # extract season or year
            season_text = kit_div.select_one("div.kit-season")
            team_name_div = kit_div.select_one("div.kit-teamname")
            if not season_text or not team_name_div:
                continue
            season = season_text.get_text(strip=True)
            team_name = team_name_div.get_text(strip=True)

            # extract year - try season first, then team_name
            year = None
            match = re.search(r"(\d{4})", season)
            if match:
                year = int(match.group(1))
            else:
                match = re.search(r"(\d{4})", team_name)
                if match:
                    year = int(match.group(1))

            # kit url
            kit_url_tag = kit_div.find('a')
            kit_url = BASE_URL + kit_url_tag['href'] if kit_url_tag else None

            kits.append({'season': season, 'year': year, 'team_name': team_name, 'url': kit_url})

    # sort desc by year
    kits_sorted = sorted(kits, key=lambda x: x['year'] if x['year'] is not None else 0, reverse=True)
    return kits_sorted

# scrape brand and image URL from kit page
def get_brand_and_image_from_kit_page(kit_url):
    if not kit_url:
        return None, None
    
    soup = get_soup(kit_url)
    if not soup:
        return None, None
    
    # extract brand
    brand_name = None
    brand_tr = None
    for tr in soup.find_all('tr'):
        td = tr.find('td')
        if td and td.get_text(strip=True) == 'Brand':
            brand_tr = tr
            break
    if brand_tr:
        brand_td = brand_tr.find_all('td')[1] if len(brand_tr.find_all('td')) > 1 else None
        if brand_td:
            brand_name = brand_td.get_text(strip=True)
    
    # extract image URL
    image_url = None
    # try to find image in top-container-img-container
    img_container = soup.select_one("div.top-container-img-container")
    if img_container:
        # try href from anchor tag first
        img_link = img_container.select_one("a")
        if img_link and img_link.get('href'):
            image_url = img_link['href']
        else:
            # fallback to img src or data-src
            img_tag = img_container.select_one("img")
            if img_tag:
                image_url = img_tag.get('src') or img_tag.get('data-src')
    
    return brand_name, image_url

# save data to CSV
def save_to_csv(data, filename=None):
    if not filename:
        filename = f"football_kit_brands.csv"
    
    with open(filename, 'w', newline='', encoding='utf-8') as csvfile:
        fieldnames = ['league', 'team', 'kit_season', 'brand', 'image_url']
        writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
        
        writer.writeheader()
        writer.writerows(data)
    
    print(f"Data saved to {filename}")

# main scraping function
def scrape_league_brands(leagues=LEAGUES):
    all_data = []
    total_teams = 0
    
    for league in leagues:
        print(f"\n=== Starting league: {league} ===")
        teams = get_teams_urls(league)
        if not teams:
            print(f"No teams found for league: {league}")
            continue
            
        print(f"Found {len(teams)} teams/countries")
        
        for i, (team_name, team_url) in enumerate(teams, 1):
            print(f"[{i}/{len(teams)}] Processing: {team_name}")
            
            soup = get_soup(team_url)
            if not soup:
                print(f"Failed to load page for {team_name}, skipping")
                continue
                
            kits = get_sorted_kits(soup)
            if not kits:
                print(f"No kits found for {team_name}, skipping")
                continue
                
            # pick the newest relevant kit; prefer 'Home' in season name
            recent_home_kit = None
            for kit in kits:
                if 'home' in kit['season'].lower():
                    recent_home_kit = kit
                    break
            # if no home kit found, take first kit
            if not recent_home_kit:
                recent_home_kit = kits[0]

            brand, image_url = get_brand_and_image_from_kit_page(recent_home_kit['url'])

            all_data.append({
                'league': league,
                'team': team_name,
                'kit_season': recent_home_kit['season'],
                'brand': brand or 'Unknown',
                'image_url': image_url or ''
            })
            
            print(f"   Kit: {recent_home_kit['season']} | Brand: {brand or 'Unknown'} | Image: {'✓' if image_url else '✗'}")
            total_teams += 1
    
    print(f"\n=== Scraping completed ===")
    print(f"Total teams/countries processed: {total_teams}")
    return all_data

if __name__ == '__main__':
    print("Starting scraping...")
    print(f"Leagues to scrape: {', '.join(LEAGUES)}")
    
    data = scrape_league_brands()
    
    if data:
        # save to CSV
        save_to_csv(data)
        
        # print summary
        print(f"\n=== Summary ===")
        print(f"Total records: {len(data)}")
        
        # count by brand
        brand_counts = {}
        for entry in data:
            brand = entry['brand']
            brand_counts[brand] = brand_counts.get(brand, 0) + 1
        
        print("\nBrand distribution:")
        for brand, count in sorted(brand_counts.items(), key=lambda x: x[1], reverse=True):
            print(f"  {brand}: {count}")

    else:
        print("No data scraped!")
