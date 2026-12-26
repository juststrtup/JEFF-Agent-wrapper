<?php
/**
 * Plugin Name: Jeff Pro V2
 * Description: Test the new Jeff Pro interface with the [jeff_pro_v2] shortcode.
 * Version: 1.0.5
 * Author: JustStartUp
 */

if ( ! defined( 'ABSPATH' ) ) {
    exit;
}

final class Jeff_Pro_V2_Plugin {

    const REST_NAMESPACE = 'jeff-pro-v2/v1';
    const API_BASE_URL   = 'https://jeff-ai-agent-ts.onrender.com';
    const VERSION        = '1.0.5';
    const SCRIPT_HANDLE  = 'jeff-pro-v2-script';
    const STYLE_HANDLE   = 'jeff-pro-v2-style';

    public static function init() {
        add_action( 'rest_api_init', array( __CLASS__, 'register_rest_routes' ) );
        add_action( 'wp_enqueue_scripts', array( __CLASS__, 'enqueue_assets' ) );
        add_shortcode( 'jeff_pro_v2', array( __CLASS__, 'render_shortcode' ) );
    }

    public static function enqueue_assets() {
        if ( is_admin() || ! is_user_logged_in() ) {
            return;
        }

        $post_id = get_queried_object_id();
        if ( ! $post_id ) {
            return;
        }

        $content = get_post_field( 'post_content', $post_id );
        $elementor_data = get_post_meta( $post_id, '_elementor_data', true );
        if (
            ! has_shortcode( (string) $content, 'jeff_pro_v2' ) &&
            false === strpos( (string) $elementor_data, 'jeff_pro_v2' )
        ) {
            return;
        }

        wp_enqueue_style(
            self::STYLE_HANDLE,
            plugins_url( 'jeff-ui.css', __FILE__ ),
            array(),
            self::VERSION
        );
        if ( ! self::has_paid_access( get_current_user_id() ) ) {
            return;
        }
        wp_enqueue_script(
            'jeff-pro-v2-marked',
            'https://cdn.jsdelivr.net/npm/marked/marked.min.js',
            array(),
            null,
            true
        );
        wp_enqueue_script(
            self::SCRIPT_HANDLE,
            plugins_url( 'js/jeff-ui.js', __FILE__ ),
            array( 'jeff-pro-v2-marked' ),
            self::VERSION,
            true
        );
    }

    private static function has_paid_access( $user_id, $subscription_grace = null ) {
        if ( current_user_can( 'manage_options' ) ) {
            return true;
        }

        $user = get_userdata( $user_id );
        if ( ! $user ) {
            return false;
        }

        $has_membership = ! function_exists( 'pmpro_hasMembershipLevel' ) || pmpro_hasMembershipLevel( null, $user_id );
        if ( null === $subscription_grace ) {
            $subscription_grace = self::is_in_grace_period( $user_id );
        }
        return in_array( 'investor', (array) $user->roles, true ) && ( $has_membership || $subscription_grace );
    }

    private static function is_in_grace_period( $user_id ) {
        if ( ! class_exists( 'PMPro_Subscription' ) || ! method_exists( 'PMPro_Subscription', 'get_subscriptions_for_user' ) ) {
            return false;
        }

        $subscriptions = PMPro_Subscription::get_subscriptions_for_user(
            $user_id,
            null,
            array( 'grace', 'grace_period' )
        );
        foreach ( (array) $subscriptions as $subscription ) {
            if ( isset( $subscription->status ) && in_array( strtolower( (string) $subscription->status ), array( 'grace', 'grace_period' ), true ) ) {
                return true;
            }
        }
        return false;
    }

    private static function issue_jwt( $user_id ) {
        if ( ! defined( 'JEFF_JWT_SECRET' ) || ! JEFF_JWT_SECRET ) {
            return new WP_Error(
                'jeff_v2_missing_jwt_secret',
                'Jeff JWT secret is not configured.'
            );
        }

        $now = time();
        $header = array( 'alg' => 'HS256', 'typ' => 'JWT' );
        $payload = array(
            'data' => array( 'user' => array( 'id' => (int) $user_id ) ),
            'jeff_allowed_modes' => array( 'general', 'investor', 'customer', 'business_model', 'campaign_builder', 'financial' ),
            'iat'  => $now,
            'exp'  => $now + HOUR_IN_SECONDS,
        );
        $encoded_header = self::base64url_encode( wp_json_encode( $header ) );
        $encoded_payload = self::base64url_encode( wp_json_encode( $payload ) );
        $signing_input = $encoded_header . '.' . $encoded_payload;
        $signature = hash_hmac( 'sha256', $signing_input, JEFF_JWT_SECRET, true );

        return $signing_input . '.' . self::base64url_encode( $signature );
    }

    private static function base64url_encode( $data ) {
        return rtrim( strtr( base64_encode( $data ), '+/', '-_' ), '=' );
    }

    public static function register_rest_routes() {
        register_rest_route(
            self::REST_NAMESPACE,
            '/refresh-token',
            array(
                'methods'             => WP_REST_Server::CREATABLE,
                'callback'            => array( __CLASS__, 'refresh_token' ),
                'permission_callback' => array( __CLASS__, 'refresh_token_permission' ),
            )
        );
    }

    public static function refresh_token_permission() {
        if ( ! is_user_logged_in() ) {
            return new WP_Error(
                'jeff_v2_not_logged_in',
                'You must be logged in to use Jeff Pro.',
                array( 'status' => 401 )
            );
        }

        $user_id = get_current_user_id();
        $subscription_grace = self::is_in_grace_period( $user_id );
        if ( ! self::has_paid_access( $user_id, $subscription_grace ) ) {
            return new WP_Error(
                'jeff_v2_premium_required',
                'Jeff Pro is included with a Premium membership.',
                array( 'status' => 403 )
            );
        }

        return true;
    }

    public static function refresh_token() {
        $user_id = get_current_user_id();
        $subscription_grace = self::is_in_grace_period( $user_id );
        $token = self::issue_jwt( $user_id );

        if ( is_wp_error( $token ) ) {
            return $token;
        }

        return rest_ensure_response( array(
            'token' => $token,
            'subscriptionGrace' => $subscription_grace,
        ) );
    }

    public static function render_shortcode() {
        if ( ! is_user_logged_in() ) {
            return self::render_login_prompt();
        }

        $user_id = get_current_user_id();
        $subscription_grace = self::is_in_grace_period( $user_id );
        if ( ! self::has_paid_access( $user_id, $subscription_grace ) ) {
            return self::render_upgrade_prompt();
        }

        return self::render_ui( self::issue_jwt( $user_id ), $subscription_grace );
    }

    private static function render_ui( $jwt, $subscription_grace ) {
        if ( is_wp_error( $jwt ) ) {
            return '<p>Jeff Pro V2 configuration error.</p>';
        }

        wp_add_inline_script(
            self::SCRIPT_HANDLE,
            'window.JEFF_PRO_V2_CONFIG = ' . wp_json_encode(
                array(
                    'jwt'           => $jwt,
                    'apiBaseUrl'    => self::API_BASE_URL,
                    'assetBaseUrl'  => untrailingslashit( plugin_dir_url( __FILE__ ) ),
                    'templateUrl'   => plugins_url( 'jeff-ui.html', __FILE__ ),
                    'refreshUrl'    => rest_url( self::REST_NAMESPACE . '/refresh-token' ),
                    'nonce'         => wp_create_nonce( 'wp_rest' ),
                    'subscriptionGrace' => $subscription_grace,
                    'billingUrl' => function_exists( 'pmpro_url' ) ? pmpro_url( 'billing' ) : home_url( '/membership-account/billing/' ),
                )
            ) . ';',
            'before'
        );

        return '<div id="jeff-pro-v2-root" class="jeff-pro-v2-root" role="region" aria-label="Jeff Pro V2"></div>';
    }

    private static function render_login_prompt() {
        return sprintf(
            '<div class="jeff-pro-prompt"><p>Log in to meet Jeff, your AI co-founder.</p><a href="%s">Log In</a></div>',
            esc_url( wp_login_url( get_permalink() ) )
        );
    }

    private static function render_upgrade_prompt() {
        return sprintf(
            '<section id="jeff-pro-v2-upgrade-prompt" aria-labelledby="jeff-pro-v2-upgrade-title"><h2 id="jeff-pro-v2-upgrade-title">Jeff Pro requires a paid membership</h2><p>All six Jeff modes are included with Premium.</p><a href="%s">Upgrade to Premium</a></section>',
            esc_url( home_url( '/wh/' ) )
        );
    }

}

Jeff_Pro_V2_Plugin::init();
