# IS211 Course Project – Book Catalogue

Rabab Abdullah
IS211 
Project Option: 1 – Book Catalogue

---

## Overview

This project is a Flask web application that allows a user to keep track of books they own.  
The user can:

- Log in  
- Search for books by ISBN using the Google Books API  
- Automatically fetch book details (title, author, pages, rating, thumbnail)  
- Save books to their personal catalogue  
- View all saved books in a table  
- Delete books from the list  

All data is stored in a local SQLite database (`books.db`).

---

## How to Run

1. Install dependencies:

   ```bash
   pip install -r requirements.txt

   ## Default Login

To access the application, use the default credentials:

- **Username:** student  
- **Password:** password

