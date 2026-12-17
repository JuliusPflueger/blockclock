def main():
    # Keep Tk and Pillow out of the spawned network process.
    from view import BlockClockApp

    BlockClockApp().run()


if __name__ == "__main__":
    main()
