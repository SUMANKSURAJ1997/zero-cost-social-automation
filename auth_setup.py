"""One-time interactive OAuth2 setup for Google Drive and YouTube accounts."""

from dotenv import load_dotenv

from clients.google_auth import DRIVE_SCOPES, YOUTUBE_SCOPES, load_credentials

load_dotenv()


def main() -> None:
    print("1/3 Authorizing Google Drive...")
    load_credentials(
        scopes=DRIVE_SCOPES,
        token_file_env="GOOGLE_DRIVE_TOKEN_FILE",
        token_json_env="GOOGLE_DRIVE_TOKEN_JSON",
        interactive=True,
    )
    print("   -> Google Drive token saved.")

    print("2/3 Authorizing YouTube (@surajsumansuraj-f5b)...")
    load_credentials(
        scopes=YOUTUBE_SCOPES,
        token_file_env="YT_SURAJSUMANSURAJ_TOKEN_FILE",
        token_json_env="YT_SURAJSUMANSURAJ_TOKEN_JSON",
        interactive=True,
    )
    print("   -> @surajsumansuraj-f5b token saved.")

    print("3/3 Authorizing YouTube (@surajthoughts)...")
    load_credentials(
        scopes=YOUTUBE_SCOPES,
        token_file_env="YT_SURAJTHOUGHTS_TOKEN_FILE",
        token_json_env="YT_SURAJTHOUGHTS_TOKEN_JSON",
        interactive=True,
    )
    print("   -> @surajthoughts token saved.")
    print("\nAll Google OAuth2 tokens are ready!")


if __name__ == "__main__":
    main()
