<?php
/**
 * logout.php - ends the session and returns to the login page.
 */
require_once __DIR__ . '/includes/bootstrap.php';

Auth::logout();
session_start();                 // fresh session just to carry the message
flash('success', 'You have been logged out.');
redirect('index.php');
