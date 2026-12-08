# Orbit 
Orbit is a map of "third places", defined as social environments away from home and work. Orbit aims to help its users discover, share, and provide their thoughts on third places locally and abroad. This app uses a map-based interface and leverages community engagement to provide users with a meaningful way to find and connect with others in the comfort of their own third place. 

## Features

- Interactive map displaying local third places.
- Search for locations by name or category.
- Submit new locations to the community.
- Automatic address geocoding and map marker placement.
- Interactive location cards connected to map markers.
- User registration and authentication.
- Persistent data storage using SQLite.

## Technologies Used

### Frontend
- HTML5
- CSS3
- JavaScript
- Leaflet.js
- OpenStreetMap

### Backend
- Python
- Flask
- Flask-Login
- Flask-CORS
- SQLite
- Nominatim Geocoding API

## Getting Started

### Prerequisites

Make sure the following are installed on your system:

- Python 3
- pip
- Git
- Visual Studio Code (recommended)
- A modern web browser

An internet connection is required to load map tiles and geocode new locations.

### Installation

Open your terminal and navigate to where you would like to install Orbit.

Clone the repository:

```bash
git clone https://github.com/rhmcgough/orbit.git
cd orbit
```

### Setting Up the Virtual Environment

Create a Python virtual environment:

```bash
python -m venv .venv
```

On macOS or Linux, use `python3` if `python` is unavailable.

#### Windows (PowerShell)

Activate the virtual environment:

```powershell
.\.venv\Scripts\Activate.ps1
```

If PowerShell prevents script execution, run:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
```

Then activate the virtual environment again:

```powershell
.\.venv\Scripts\Activate.ps1
```

#### macOS / Linux

Activate the virtual environment:

```bash
source .venv/bin/activate
```

### Installing Dependencies

Install the required Python packages:

```bash
python -m pip install -r requirements.txt
```

### Initializing the Database

Initialize the SQLite database and populate it with sample third places:

```bash
python seed_locations.py
```

This command creates the `orbit.db` database and populates it with six sample locations in Fullerton, California, if the locations table is empty.

The database includes tables for:

- Users
- Locations
- Reviews
- Events
- RSVPs
- Bookmarks

## Running Locally

Start the Flask development server:

```bash
python flask_api.py
```

Once the server is running, open your web browser and navigate to:

http://localhost:5150

Keep the terminal running while using the application.

To stop the server, press `Ctrl + C` in the terminal.

## Map Integration

Orbit uses Leaflet.js and OpenStreetMap to display an interactive map of third places.

The Nominatim Geocoding API converts submitted street addresses into latitude and longitude coordinates.

Users can select location cards to navigate to their corresponding map markers. Map markers also update when users search for locations or submit new places.

## Contributors

- [Joshua Larracas](https://github.com/jlarracas310)
- [Monica Soliman](https://github.com/monica-ss1)
- [Gilbert Cervantes](https://github.com/GilbertD23)
- [Ryan McGough](https://github.com/rhmcgough/)
