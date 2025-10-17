<?php
/**
 * Plugin Name: YouTube Downloader iFrame
 * Description: Embed YouTube Downloader via iFrame shortcode
 * Version: 1.0
 * Author: Your Name
 */

// Prevent direct access
if (!defined('ABSPATH')) {
    exit;
}

/**
 * Shortcode: [youtube_downloader]
 * Usage: Add [youtube_downloader] to any page/post
 */
function youtube_downloader_iframe_shortcode($atts) {
    // Parse shortcode attributes
    $atts = shortcode_atts(array(
        'height' => '800',
        'url' => 'http://your-app-domain.com', // Replace with your deployed app URL
    ), $atts);
    
    // Sanitize inputs
    $height = absint($atts['height']);
    $url = esc_url($atts['url']);
    
    // Return iframe HTML
    ob_start();
    ?>
    <div class="youtube-downloader-wrapper" style="width: 100%; max-width: 1200px; margin: 0 auto;">
        <iframe 
            src="<?php echo $url; ?>" 
            width="100%" 
            height="<?php echo $height; ?>px"
            frameborder="0"
            style="border: none; border-radius: 12px; box-shadow: 0 4px 20px rgba(0,0,0,0.1);"
            allowfullscreen
            loading="lazy">
        </iframe>
    </div>
    <style>
        .youtube-downloader-wrapper {
            padding: 20px 0;
        }
        @media (max-width: 768px) {
            .youtube-downloader-wrapper iframe {
                height: 600px !important;
            }
        }
    </style>
    <?php
    return ob_get_clean();
}
add_shortcode('youtube_downloader', 'youtube_downloader_iframe_shortcode');

/**
 * Alternative shortcode with custom URL parameter
 * Usage: [youtube_downloader url="http://your-domain.com" height="900"]
 */
