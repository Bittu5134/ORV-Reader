import json
import os
import praw
import re
from datetime import datetime
from pathlib import Path

import frontmatter

# Retrieve credentials from environment variables
client_id = os.environ.get("REDDIT_CLIENT_ID")
client_secret = os.environ.get("REDDIT_CLIENT_SECRET")
user_agent = "by u/RealNPC_"
username = "RealNPC_"
password = os.environ.get("REDDIT_PASSWORD")
subreddit_name = os.environ.get("SUBREDDIT")
CHAPTERS_DIR = Path(__file__).resolve().parents[2] / "chapters" / "cont" / "mtl"

def create_reddit_post(title, selftext):
    if not all([client_id, client_secret, user_agent, username, password, subreddit_name]):
        print("Error: One or more Reddit API credentials or the subreddit name are not set as environment variables.")
        return None

    try:
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
            username=username,
            password=password,
        )

        subreddit = reddit.subreddit(subreddit_name)

        # Fetch flair templates and find the one matching "Side Stories"
        flair_id = None
        for flair in subreddit.flair.link_templates:
            if flair['text'].lower() == "side stories":
                flair_id = flair['id']
                break

        if flair_id:
            submission = subreddit.submit(title, selftext=selftext, spoiler=True, flair_id=flair_id)
            print(f"Successfully created spoiler post with flair: {submission.url}")
        else:
            submission = subreddit.submit(title, selftext=selftext, spoiler=True)
            print(f"Successfully created spoiler post (no matching flair found): {submission.url}")
        
        return submission

    except praw.exceptions.RedditAPIException as e:
        print(f"Error creating post: {e}")
        return None
    except Exception as e:
        print(f"An unexpected error occurred: {e}")
        return None
        

def unpin_previous_sticky(reddit, subreddit_name):
    try:
        subreddit = reddit.subreddit(subreddit_name)
        search_results = subreddit.search('title:"Side Stories"', sort='new', limit=5)
        print(search_results)
        for post in search_results:
            if isinstance(post, praw.models.Submission):
                if post.author and post.author.name.lower() == username.lower() and post.stickied:
                    if re.match(r"^Side Stories \d{3}", post.title):
                        post.mod.sticky(state=False)
                        print(f"Unpinned previous sticky post: '{post.title}'")
                        return True
        print("No matching stickied post found to unpin.")
        return False
    except praw.exceptions.RedditAPIException as e:
        print(f"Error searching for or unpinning post: {e}")
        return False
    except Exception as e:
        print(f"An unexpected error occurred while searching/unpinning: {e}")
        return False


def pin_reddit_post(submission):
    if not submission:
        print("No submission object provided, cannot pin.")
        return

    try:
        subreddit = submission.subreddit
        submission.mod.sticky(state=True, bottom=False)
        print(f"Post '{submission.title}' pinned as the first sticky in r/{subreddit.display_name}")

    except praw.exceptions.RedditAPIException as e:
        print(f"Error pinning post: {e}")
    except Exception as e:
        print(f"An unexpected error occurred while pinning: {e}")

def find_latest_chapter(chapters_dir):
    """Return the newest sequel chapter (highest numeric slug) or None.

    Returns a dict with slug, chapter_number and the Reddit post title.
    """
    try:
        latest_slug = None
        latest_post = None
        for path in chapters_dir.glob("*.md"):
            post = frontmatter.load(path)
            slug = str(post.get("slug", ""))
            if slug.isdigit() and (latest_slug is None or int(slug) > int(latest_slug)):
                latest_slug, latest_post = slug, post

        if latest_post is None:
            print(f"Error: No numbered chapters found in {chapters_dir}")
            return None

        # The displayed chapter number is the slug itself (e.g. "1069 Episode 68. ...")
        chapter_number = int(latest_slug)
        episode_match = re.match(r"Episode\s*(\d+)\.?\s*(.*)", str(latest_post.get("title", "")))
        if not episode_match:
            print("Warning: Unexpected title format in latest chapter front matter.")
            return None

        episode_number = episode_match.group(1)
        remaining_title = episode_match.group(2).strip()
        formatted_title = f"Side Stories {chapter_number} • Episode {episode_number} ‒ {remaining_title} ‒ [Release Discussion]"
        return {"slug": latest_slug, "chapter_number": chapter_number, "title": formatted_title}
    except Exception as e:
        print(f"An unexpected error occurred while reading chapters: {e}")
        return None

if __name__ == "__main__":
    latest = find_latest_chapter(CHAPTERS_DIR)
    extracted_title = latest["title"] if latest else None
    current_date = datetime.now().strftime("%d-%m-%Y")

    if not all([client_id, client_secret, user_agent, username, password, subreddit_name]):
        print("Error: Reddit API credentials or subreddit name not fully set. Cannot proceed.")
    elif extracted_title:
        chapter_url = f"https://orv.pages.dev/read/cont/mtl/{latest['slug']}/"
        reddit = praw.Reddit(
            client_id=client_id,
            client_secret=client_secret,
            user_agent=user_agent,
            username=username,
            password=password,
        )
        unpin_previous_sticky(reddit, subreddit_name)

        selftext = f"""___

**Author:** Sing Shong \\
**Release Date:** {current_date}

Discussion thread for the latest chapter of ORV Side Stories.

___

**Read the chapter**

* [Munpia](https://link.munpia.com/n/104753)
* [Naver](http://naver.me/5eOtt9rN)
* [ORV-Reader]({chapter_url}) (edited MTL)
* [Download EPUB](https://orv.pages.dev/download) (edited MTL)
___

All Discussions: [Github](https://github.com/Bittu5134/ORV-Reader/discussions) \\
Previous Posts: [Reddit](https://www.reddit.com/r/OmniscientReader/search/?q=author%3Arealnpc_+title%3Adiscussion&type=posts&sort=new) \\
Chapter Comments: [ORV-Reader]({chapter_url}#comments)

___

- Please support the Authors by purchasing chapters on Munipa or Naver.
- Contact u/jdcomplex and show her proof of purchase to get access to a superior TL of the side stories.
- If for some reason you can't buy the chapters then consider writing Reviews for ORV on Goodreads and/or other places.
- Spreading word about a Story is another good way to show your appreciation for the Authors.

___"""
        new_submission = create_reddit_post(extracted_title, selftext)
        if new_submission:
            pass
            # pin_reddit_post(new_submission)
    else:
        print("Could not extract a valid title. Not creating or pinning Reddit post.")
