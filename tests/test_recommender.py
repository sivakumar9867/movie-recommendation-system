from pathlib import Path
from html.parser import HTMLParser
import xml.etree.ElementTree as ET

import pytest
from flask import render_template_string

from app import MovieRecommender, create_app, generated_poster_svg, slugify


PROJECT_ROOT = Path(__file__).resolve().parents[1]


class PosterImageParser(HTMLParser):
    def __init__(self):
        super().__init__()
        self.images = []

    def handle_starttag(self, tag, attrs):
        if tag == "img":
            self.images.append(dict(attrs))


@pytest.fixture(scope="module")
def recommender():
    return MovieRecommender(PROJECT_ROOT / "data" / "movies.csv")


@pytest.fixture(scope="module")
def client():
    app = create_app({"TESTING": True})
    return app.test_client()


def test_catalogue_has_500_unique_titles_and_available_local_posters(recommender):
    movies = recommender.all_movies()

    assert recommender.movie_count == 500
    assert len(recommender.index) == len(movies) == 500
    assert recommender.movies["title"].is_unique
    assert len({movie["slug"] for movie in movies}) == 500

    poster_files = set((PROJECT_ROOT / "static" / "posters").glob("*.jpg"))
    assert len(poster_files) == 500
    for movie in movies:
        poster_url = movie["poster_url"]
        assert poster_url.startswith("/static/posters/")
        poster_file = PROJECT_ROOT / poster_url.lstrip("/")
        assert poster_file in poster_files, f"Missing local poster for {movie['title']}"
        assert poster_file.read_bytes().startswith(b"\xff\xd8\xff")


def test_pawan_kalyan_fan_shelf_has_twelve_films(recommender):
    titles = {movie["title"] for movie in recommender.power_star_movies()}

    assert len(titles) == 12
    assert {"Gabbar Singh", "Bheemla Nayak", "Jalsa"} <= titles


def test_movie_years_are_formatted_without_decimal_suffix(recommender):
    assert recommender.get_movie("Kushi")["year"] == "2023"
    assert recommender.get_movie("Bheemla Nayak")["year"] == "2022"


def test_sita_ramam_uses_its_existing_local_poster(recommender):
    movie = recommender.get_movie("Sita Ramam")

    assert movie["poster_url"] == "/static/posters/029-sita-ramam.jpg"
    assert (PROJECT_ROOT / movie["poster_url"].lstrip("/")).is_file()


def test_movie_recommendations_preserve_ranking_and_exclude_the_source(recommender):
    recommendations = recommender.recommend("Kushi")

    assert [movie["title"] for movie in recommendations] == [
        "Ramayya Vasthavayya",
        "Majili",
        "Janatha Garage",
        "Manam",
        "Ye Maaya Chesave",
        "Mahanati",
    ]
    assert all(movie["title"] != "Kushi" for movie in recommendations)
    assert all(0 <= movie["similarity"] <= 1 for movie in recommendations)
    assert all(
        recommendations[index]["ranking_score"]
        >= recommendations[index + 1]["ranking_score"]
        for index in range(len(recommendations) - 1)
    )


def test_genre_recommendations_match_selected_genres_and_break_ties_by_title(recommender):
    recommendations = recommender.recommend_by_genres(["Romance"])

    assert [movie["title"] for movie in recommendations] == [
        "18 Pages",
        "Anandam",
        "Chanti",
        "Chukkallo Chandrudu",
        "Geetha Govindam",
        "Oh My Friend",
    ]
    assert all("Romance" in movie["genres"] for movie in recommendations)


def test_combined_recommendations_apply_the_existing_genre_boost(recommender):
    recommendations = recommender.recommend("Tholi Prema", ["Romance"])

    assert [movie["title"] for movie in recommendations[:3]] == [
        "Badri",
        "Bodyguard",
        "Darling",
    ]
    for movie in recommendations:
        assert movie["matched_genres"] == ["Romance"]
        assert movie["ranking_score"] == pytest.approx(
            movie["similarity"] + 0.1
        )


@pytest.mark.parametrize("top_n", [0, -1, 1.5, True])
def test_recommendations_reject_invalid_result_limits(recommender, top_n):
    with pytest.raises(ValueError, match="positive integer"):
        recommender.recommend("Kushi", top_n=top_n)
    with pytest.raises(ValueError, match="positive integer"):
        recommender.recommend_by_genres(["Romance"], top_n=top_n)


def test_unknown_titles_and_genres_are_rejected(recommender):
    with pytest.raises(ValueError, match="Choose a movie"):
        recommender.recommend("Not a Telugu Movie")
    with pytest.raises(ValueError, match="Unknown genres"):
        recommender.recommend("Kushi", ["Imaginary"])
    with pytest.raises(ValueError, match="at least one genre"):
        recommender.recommend_by_genres([])


def test_duplicate_slugs_are_disambiguated_without_changing_title_slugs(recommender):
    mad_films = [movie for movie in recommender.all_movies() if slugify(movie["title"]) == "mad"]

    assert len(mad_films) == 2
    assert {movie["slug"] for movie in mad_films} == {"mad", "mad-2"}


def test_homepage_get_renders_the_existing_discovery_sections(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"THE TELUGU FILM CLUB" in response.data
    assert b"Power Star" in response.data
    assert b"Search by Hero" in response.data
    assert b"Find a film" in response.data


def test_local_poster_images_include_collision_safe_generated_fallbacks(client, recommender):
    parser = PosterImageParser()
    parser.feed(client.get("/").get_data(as_text=True))
    local_posters = [
        image
        for image in parser.images
        if image.get("src", "").startswith("/static/posters/")
    ]

    assert len(local_posters) >= recommender.movie_count
    for image in local_posters:
        title = image["alt"].removeprefix("Poster for ")
        assert image["data-fallback"] == (
            f"/poster-art/{recommender.poster_slugs[title]}.svg"
        )
        assert image["loading"] == "lazy" or image["loading"] == "eager"
        assert image["decoding"] == "async"

    fallback = client.get(local_posters[0]["data-fallback"])
    assert fallback.status_code == 200
    assert fallback.mimetype == "image/svg+xml"


def test_poster_macro_keeps_alternate_then_generated_fallback(client):
    template = (PROJECT_ROOT / "templates" / "index.html").read_text(
        encoding="utf-8"
    )
    macro_start = "{% macro poster"
    macro = (
        macro_start
        + template.split(macro_start, 1)[1].split("{%- endmacro %}", 1)[0]
        + "{%- endmacro %}"
    )
    movie = {
        "title": "Fixture Film",
        "slug": "fixture-film",
        "poster_url": "/static/posters/primary.jpg",
        "poster_alt_url": "https://example.test/alternate.jpg",
    }

    with client.application.test_request_context():
        markup = render_template_string(macro + "{{ poster(movie) }}", movie=movie)
        same_url_movie = {
            **movie,
            "poster_alt_url": movie["poster_url"],
        }
        same_url_markup = render_template_string(
            macro + "{{ poster(movie) }}", movie=same_url_movie
        )

    assert 'src="/static/posters/primary.jpg"' in markup
    assert 'data-alternate="https://example.test/alternate.jpg"' in markup
    assert 'data-fallback="/poster-art/fixture-film.svg"' in markup
    assert 'data-alternate=""' in same_url_markup


def test_poster_error_handler_attempts_alternate_svg_then_accessible_unavailable_state():
    template = (PROJECT_ROOT / "templates" / "index.html").read_text(
        encoding="utf-8"
    )
    alternate_check = template.index("if (alternate && img.dataset.alternateTried !== 'yes')")
    alternate_attempt = template.index("img.dataset.alternateTried = 'yes';", alternate_check)
    alternate_source = template.index("img.src = alternate;", alternate_attempt)
    svg_check = template.index("if (fallback && img.dataset.fallbackTried !== 'yes')", alternate_source)
    svg_attempt = template.index("img.dataset.fallbackTried = 'yes';", svg_check)
    svg_source = template.index("img.src = fallback;", svg_attempt)
    unavailable_state = template.index("img.hidden = true;", svg_source)

    assert alternate_check < alternate_attempt < alternate_source < svg_check
    assert svg_check < svg_attempt < svg_source < unavailable_state
    assert "frame.setAttribute('role', 'img');" in template[unavailable_state:]
    assert "frame.setAttribute('aria-label', `Poster unavailable for" in template[unavailable_state:]


def test_health_reports_catalogue_and_fan_shelf_counts(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {
        "status": "ok",
        "movies": 500,
        "pawan_kalyan_films": 12,
    }


def test_movie_based_recommendation_form_request(client):
    response = client.post("/", data={"movie": "Kushi"})

    assert response.status_code == 200
    assert b"Because you liked" in response.data
    assert b"Ramayya Vasthavayya" in response.data
    assert b"YOUR STARTING POINT" in response.data


def test_genre_only_recommendation_form_request(client):
    response = client.post("/", data={"genres": ["Romance"]})

    assert response.status_code == 200
    assert b"A little more" in response.data
    assert b"18 Pages" in response.data
    assert b"GENRE MATCH" in response.data


def test_combined_recommendation_form_request(client):
    response = client.post(
        "/", data={"movie": "Tholi Prema", "genres": ["Romance"]}
    )

    assert response.status_code == 200
    assert b"Because you liked" in response.data
    assert b"Badri" in response.data
    assert b"CONTENT SIMILARITY" in response.data
    assert b"Romance" in response.data


def test_empty_recommendation_form_shows_validation_error(client):
    response = client.post("/", data={})

    assert response.status_code == 200
    assert b"Choose a movie, select one or more genres" in response.data
    assert b'role="alert"' in response.data


def test_invalid_genre_form_submission_shows_validation_error(client):
    response = client.post("/", data={"genres": ["Imaginary"]})

    assert response.status_code == 200
    assert b"Unknown genres: Imaginary" in response.data


def test_unknown_movie_form_submission_shows_validation_error(client):
    response = client.post("/", data={"movie": "Not a Telugu Movie"})

    assert response.status_code == 200
    assert b"Choose a movie from the catalogue." in response.data


def test_valid_generated_poster_route_returns_parseable_svg(client, recommender):
    movie = recommender.get_movie("Arjun Reddy")
    response = client.get(f"/poster-art/{movie['slug']}.svg")

    assert response.status_code == 200
    assert response.mimetype == "image/svg+xml"
    assert response.headers["X-Content-Type-Options"] == "nosniff"
    root = ET.fromstring(response.data)
    assert root.tag == "{http://www.w3.org/2000/svg}svg"


def test_generated_poster_routes_preserve_titles_with_colliding_slugs(client, recommender):
    mad_films = [
        movie
        for movie in recommender.all_movies()
        if slugify(movie["title"]) == "mad"
    ]

    labels = {
        ET.fromstring(client.get(f"/poster-art/{movie['slug']}.svg").data).attrib[
            "aria-label"
        ]
        for movie in mad_films
    }

    assert labels == {
        f"Illustrated local poster for {movie['title']}" for movie in mad_films
    }


@pytest.mark.parametrize("path", ["/poster-art/unknown-movie.svg", "/poster-art/Bad!.svg"])
def test_invalid_or_unknown_generated_poster_routes_return_404(client, path):
    assert client.get(path).status_code == 404


def test_generated_poster_escapes_dynamic_text_and_remains_valid_xml():
    svg = generated_poster_svg(
        {
            "title": 'A <script>& "Story"',
            "genres": ["Drama & Fantasy"],
            "director": "A <Director>",
            "year": "2024",
            "star": "",
        }
    )

    assert b"&lt;SCRIPT&gt;&amp;" in svg
    assert b"<script>" not in svg
    root = ET.fromstring(svg)
    assert root.attrib["aria-label"] == 'Illustrated local poster for A <script>& "Story"'


def test_slugify_is_stable():
    assert slugify("Attarintiki Daredi") == "attarintiki-daredi"
