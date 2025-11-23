from email.mime import base


class SongExtractor:
    def __init__(self, n_pages, band_name=None, artist_code = None):
        # Check if either the band name or the artist code is provided
        if not band_name and not artist_code:
            raise ValueError("Either band_name or artist_code must be provided.")
        self.n_pages = n_pages
        if band_name:
            self.band_name = self.generate_band_name(band_name)
        self.base_url = "https://www.setlist.fm/"
        self.songs = []
        self.artist_code = artist_code

    def generate_band_name(self, band_name):
        band_name = band_name.lower().split()
        return '+'.join(band_name)
    
    def get_concert_urls(self):
        import requests
        from bs4 import BeautifulSoup
        all_concert_urls = []
        for i in range(1, self.n_pages + 1):
            if self.artist_code:
                url = f'https://www.setlist.fm/search?artist={self.artist_code}&page={i}'  # Query result page assuming the band name is unique
            else:
                url = f'https://www.setlist.fm/search?page={i}&query={self.band_name}'  # Query result page assuming the band name is unique
            response = requests.get(url)
            if response.status_code == 200:
                    content = response.text
                    soup = BeautifulSoup(content, 'html.parser')
                    content_boxes = soup.find_all('div', class_='row contentBox visiblePrint')
                    h2_elements = [h2 for box in content_boxes for h2 in box.find_all('h2')]
                    hrefs = [h2.find('a')['href'] for h2 in h2_elements if h2.find('a')]
                    final_urls = ['https://www.setlist.fm/' + href for href in hrefs]
                    all_concert_urls.extend(final_urls)
            else:
                print(f"Failed to retrieve content for page {i}. Status code: {response.status_code}")
        print(f"Found {len(all_concert_urls)} concert URLs.")
        return all_concert_urls
    
    def extract_songs_from_concert(self, concert_url):
        import requests
        from bs4 import BeautifulSoup
        import re
        import json

        response = requests.get(concert_url)
        if response.status_code == 200:
                content = response.text
        else:
            print(f"Failed to retrieve content from {concert_url}. Status code: {response.status_code}")
            return []
       
        soup = BeautifulSoup(content, 'html.parser')
        script_tag = soup.find('script', string=re.compile(r'YouTubeSearch\.setPlaylist'))
        
        if script_tag:
            script_content = script_tag.string
            json_pattern = re.compile(r'YouTubeSearch\.setPlaylist\((\[.*\]), false\);')
            match = json_pattern.search(script_content)

        else:
            print("No matching script tag found.")
            match = None

        if match:
            json_content = match.group(1)
            songs = [i['song'] for i in json.loads(json_content)]
        else:
            print("No matching content found.")
            songs = []

        # Extract artist
        artist = soup.find('meta', property='qc:artist')['content']

        # Extract venue
        venue = soup.find('meta', property='qc:venue')['content']

        # Extract date
        date_block = soup.find('div', class_='dateBlock')
        month = date_block.find('span', class_='month').text
        day = date_block.find('span', class_='day').text
        year = date_block.find('span', class_='year').text
        date = f"{year}-{month}-{day}"

        # print(f"Extracted {len(songs)} songs from {artist} at {venue} on {date}")
        return (artist,venue,date),songs
    
    def extract(self):
        import pandas as pd
        import hashlib
        import tqdm
        all_concert_urls = self.get_concert_urls()
        all_songs = {}
        for url in all_concert_urls:
            avd,songs = self.extract_songs_from_concert(url)
            if len(songs) > 0:
                all_songs[avd] = songs
                
        # Convert the dictionary to a list of dictionaries
        rows = []
        # for (artist, venue, date), songs in tqdm(all_songs.items()):
        for (artist, venue, date), songs in all_songs.items():
            hash_concert = hashlib.md5(f"{artist}{venue}{date}".encode()).hexdigest()
            row = {
                "artist": artist,
                "venue": venue,
                "date": date,
                "concert_id": hash_concert,
                "songs": songs
            }
            rows.append(row)

        df = pd.DataFrame(rows).set_index(['artist', 'venue', 'date']).explode('songs').reset_index()
        df.date = pd.to_datetime(df.date)
        df['country'] = df.venue.str.split(',').str[-1]
        return df
         