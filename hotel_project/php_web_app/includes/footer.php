<?php
/**
 * includes/footer.php
 * ===================
 * Shared bottom of every page: closes the layout and loads the JavaScript.
 */
?>
</main>
<footer class="footer">
    &copy; <?= date('Y') ?> <?= e(APP_NAME) ?> Hotel Management System &middot; BIT221 Final Project
    &middot; Design inspired by <a href="https://www.laliste.com/" target="_blank" rel="noopener">La Liste</a>
    <div class="footer-mark" aria-hidden="true"><?= e(APP_NAME) ?></div>
</footer>
<script src="assets/js/app.js"></script>
</body>
</html>
